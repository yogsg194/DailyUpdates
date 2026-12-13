import io
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import requests
from allauth.socialaccount.models import SocialApp
from django.contrib.sites.models import Site
from django.core.cache import cache
from django.core.management import call_command, CommandError
from django.test import TestCase, override_settings

from .management.commands.audit_integrations import Command
from .services.news import forecast
from .services import youtube_service as yt


@override_settings(SITE_ID=1, ALLOWED_HOSTS=['portal.invalid'],
                   CACHES={'default': {'BACKEND':'django.core.cache.backends.locmem.LocMemCache',
                                      'LOCATION':'audit-test'}},
                   NEWSAPI_ENABLED=False, NEWS_API_KEY=None, GEMINI_API_KEY='fake',
                   GEMINI_MODEL='model', WEATHER_API_KEY='fake', YOUTUBE_API_KEY='fake')
class AuditTests(TestCase):
    def setUp(self):
        cache.clear()
        Site.objects.exclude(pk=1).filter(domain='example.com').update(domain='other.invalid')
        Site.objects.update_or_create(pk=1, defaults={'domain':'example.com','name':'example.com'})
        Site.objects.clear_cache()

    def test_audit_read_only(self):
        out = io.StringIO()
        call_command('audit_integrations',host='portal.invalid',stdout=out)
        self.assertIn('Linked Google apps: 0',out.getvalue())
        self.assertIn('Host matches: False',out.getvalue())
        self.assertNotIn('fake',out.getvalue())
        with self.assertRaises(CommandError):
            call_command('audit_integrations',host='portal.invalid',initialize_google=True)
        self.assertFalse(SocialApp.objects.exists())

    def test_google_initialization_and_redirect(self):
        with patch('news_app.management.commands.audit_integrations.hidden',
                   side_effect=['example.apps.googleusercontent.com','mock-secret']):
            Command().initialize('portal.invalid')
        self.assertEqual(Site.objects.get_current().domain, 'portal.invalid')
        with self.assertRaises(CommandError):
            Command().initialize('portal.invalid')
        with patch('requests.sessions.Session.request',side_effect=AssertionError('Unexpected network')):
            response = self.client.post('/accounts/google/login/',secure=True,HTTP_HOST='portal.invalid')
        self.assertEqual(response.status_code,302)
        self.assertEqual(parse_qs(urlsplit(response.url).query)['redirect_uri'],
                         ['https://portal.invalid/accounts/google/login/callback/'])

    @override_settings(NEWS_PROVIDER='newsapi')
    def test_news_gate_blocks_generation(self):
        with patch('news_app.services.ai.generate') as generate, patch('requests.get') as http:
            with self.assertLogs('dailyupdates.integrations') as capture:
                response = self.client.post('/api/ai/chat/',{'message':'Top stories'},
                                            content_type='application/json', HTTP_HOST='portal.invalid')
            self.assertEqual(response.status_code,503)
            self.assertIn('production_disabled',str(capture.output))
            generate.assert_not_called()
            http.assert_not_called()

    def test_weather_diagnostic_redacts(self):
        with patch('requests.get') as get, self.assertLogs('dailyupdates.integrations') as capture:
            get.return_value.status_code = 403
            get.return_value.raise_for_status.side_effect = requests.HTTPError('key=private-value')
            self.assertEqual(forecast('PrivateCity'),{})
        line = str(capture.output)
        self.assertIn('weather event=upstream_failure http=403',line)
        self.assertNotIn('private-value',line)
        self.assertNotIn('PrivateCity',line)

    def test_live_cooldown_does_not_slide(self):
        with patch.object(yt,'read_state',return_value={'retry':1800000300}), \
                patch.object(yt,'writer'), patch.object(yt,'save') as save, \
                patch.object(yt.time,'time',return_value=1800000200), patch('requests.get') as http:
            yt.listing(True)
            self.assertEqual(save.call_args.args[0]['retry'],1800000300)
            http.assert_not_called()

    def test_unlinked_app_is_not_available(self):
        from allauth.socialaccount.adapter import get_adapter
        from django.test import RequestFactory
        SocialApp.objects.create(provider='google', name='Unlinked', client_id='fake', secret='mock')
        request = RequestFactory().get('/', HTTP_HOST='portal.invalid')
        with self.assertRaises(SocialApp.DoesNotExist):
            get_adapter().get_app(request, provider='google')
        with self.assertRaises(CommandError):
            Command().initialize('portal.invalid')
