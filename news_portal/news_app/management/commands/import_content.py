"""Opt-in import of a trusted, private Django JSON export onto empty tables."""
import json
from pathlib import PurePosixPath

from django.contrib.auth.hashers import identify_hasher
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from news_app.models import BlogPost, Comment, User


def validate(records):
    models = {'news_app.user': User, 'news_app.blogpost': BlogPost, 'news_app.comment': Comment}
    ids = {name: set() for name in models}
    parents = set()
    try:
        for record in records:
            name = record['model']
            model = models[name]
            pk = record['pk']
            if type(pk) is not int or pk <= 0 or pk in ids[name]:
                raise ValueError
            ids[name].add(pk)
            fields = record['fields']
            if set(fields) != {f.name for f in model._meta.fields if not f.primary_key}:
                raise ValueError
            if model is User:
                identify_hasher(fields['password'])
            elif model is BlogPost:
                path = PurePosixPath(fields['image'])
                if path.parent != PurePosixPath('blog_images') or chr(92) in fields['image']:
                    raise ValueError
            else:
                parents.add(fields['blog'])
        if not records or not parents.issubset(ids['news_app.blogpost']):
            raise ValueError
    except (KeyError, ValueError, TypeError):
        raise CommandError('Invalid content, password hash or comment relationship.') from None


class Command(BaseCommand):
    help = 'Validate a trusted custom-user, post and comment export. Apply only to empty PostgreSQL tables.'

    def add_arguments(self, parser):
        parser.add_argument('fixture')
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        try:
            with open(options['fixture'], encoding='utf-8-sig') as source:
                records = json.load(source)
        except (OSError, ValueError):
            raise CommandError('Expected a readable UTF-8 JSON fixture.') from None
        validate(records)
        if not options['apply']:
            self.stdout.write('Validated locally. No data sent.')
            return
        if connection.vendor != 'postgresql':
            raise CommandError('Import requires PostgreSQL.')
        from django.core import serializers
        from django.core.management.color import no_style

        models = [User, BlogPost, Comment]
        with transaction.atomic():
            with connection.cursor() as cursor:
                tables = ', '.join(connection.ops.quote_name(m._meta.db_table) for m in models)
                cursor.execute('LOCK TABLE ' + tables + ' IN ACCESS EXCLUSIVE MODE NOWAIT')
                if any(model.objects.exists() for model in models):
                    raise CommandError('Destination must have empty user, post and comment tables.')
                for obj in serializers.deserialize('python', records):
                    obj.save(force_insert=True)
                connection.check_constraints()
                for sql in connection.ops.sequence_reset_sql(no_style(), models):
                    cursor.execute(sql)
        self.stdout.write('Imported. Verify counts and image delivery.')
