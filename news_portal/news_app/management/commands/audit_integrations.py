"""Read-only by default. No API calls, credentials or user records in output."""
import getpass
import sys
import warnings

import certifi
from allauth.socialaccount.models import SocialApp
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sites.models import Site
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, connection, transaction
from django.urls import reverse


def hidden(prompt):
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        try:
            value = getpass.getpass(prompt).strip()
        except (getpass.GetPassWarning, EOFError):
            raise CommandError('Use a private interactive terminal with hidden input.') from None
    if not value or any(c.isspace() for c in value):
        raise CommandError('Missing or malformed credential.')
    return value


class Command(BaseCommand):
    help = 'Report integration readiness. Explicit flags initialize a new Google app or first admin.'

    def add_arguments(self, parser):
        parser.add_argument('--host', required=True, help='Public hostname only, without https://')
        parser.add_argument('--initialize-google', action='store_true')
        parser.add_argument('--create-admin', action='store_true')

    def handle(self, *args, **options):
        host = options['host'].lower()
        if host not in settings.ALLOWED_HOSTS or not host or any(c in host for c in '/:@*'):
            raise CommandError('Choose an exact hostname in ALLOWED_HOSTS.')
        tls = connection.settings_dict.get('OPTIONS', {})
        verified = (connection.vendor == 'postgresql' and tls.get('sslmode') == 'verify-full'
                    and tls.get('sslrootcert') == certifi.where())
        if options['initialize_google'] or options['create_admin']:
            if settings.DEBUG or not verified or not sys.stdin.isatty():
                raise CommandError('Initialization requires production settings, verified PostgreSQL and a terminal.')
        self.stdout.write(f'Production TLS configuration: {verified}. Site ID: {settings.SITE_ID}')
        self.stdout.write(f'News provider: {settings.NEWS_PROVIDER}')
        for name in ('GEMINI_API_KEY', 'GEMINI_MODEL', 'WEATHER_API_KEY', 'YOUTUBE_API_KEY', 'NEWS_API_KEY'):
            value = getattr(settings, name, None)
            state = 'absent' if not value else 'present'
            if value and (value != value.strip() or value.startswith(("\'", '"'))):
                state = 'check whitespace or quotes'
            if name == 'NEWS_API_KEY' and not settings.NEWSAPI_ENABLED:
                state = 'unused with RSS'
            self.stdout.write(f'{name}: {state}')
        self.stdout.write('Google callback: https://' + host + reverse('google_callback'))
        try:
            site = Site.objects.filter(pk=settings.SITE_ID).first()
            apps = SocialApp.objects.filter(provider='google', sites__pk=settings.SITE_ID)
            admin = get_user_model().objects.filter(is_superuser=True, is_active=True).exists()
            self.stdout.write(f'Site exists: {bool(site)}. Host matches: {bool(site and site.domain == host)}')
            self.stdout.write(f'Linked Google apps: {apps.count()}. Active superuser: {admin}')
            if apps.count() == 1:
                app = apps.get()
                self.stdout.write(f'Google credential fields populated: {bool(app.client_id.strip() and app.secret.strip())}')
            if options['initialize_google']:
                self.initialize(host)
            if options['create_admin']:
                if admin:
                    self.stdout.write('Active superuser already present. Skipped creation.')
                else:
                    call_command('createsuperuser', interactive=True)
        except DatabaseError:
            raise CommandError('Database operation failed. Check connectivity, migrations and constraints.') from None

    def initialize(self, host):
        if SocialApp.objects.filter(provider='google').exists():
            raise CommandError('Google app already exists. Review its Sites association in admin.')
        client = hidden('Google OAuth web client ID: ')
        if not client.endswith('.apps.googleusercontent.com'):
            raise CommandError('Expected a Google OAuth web client ID.')
        secret = hidden('Google OAuth client secret: ')
        with transaction.atomic():
            site = Site.objects.select_for_update().filter(pk=settings.SITE_ID).first()
            if site and site.domain not in (host, 'example.com'):
                raise CommandError('Existing Site belongs to another domain. Review manually.')
            if SocialApp.objects.filter(provider='google').exists():
                raise CommandError('Google app already exists.')
            if not site:
                site = Site.objects.create(pk=settings.SITE_ID, domain=host, name='DailyUpdates')
            elif site.domain == 'example.com':
                site.domain, site.name = host, 'DailyUpdates'
                site.save()
            app = SocialApp.objects.create(provider='google', name='Google', client_id=client, secret=secret)
            app.sites.add(site)
        self.stdout.write('Site and Google app linked.')
