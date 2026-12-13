"""Offline production smoke test. Run directly with the deployment dependencies."""
import os
import certifi
import secrets
from unittest.mock import patch

HOST = 'dailyupdates-test.onrender.com'
os.environ.update(
    DJANGO_SETTINGS_MODULE='news_portal.settings', RENDER_EXTERNAL_HOSTNAME=HOST,
    DJANGO_SECRET_KEY=secrets.token_urlsafe(64), DEBUG='true', CACHE_URL='',
    ALLOWED_HOSTS='', CSRF_TRUSTED_ORIGINS='', NEWS_PROVIDER='newsapi', NEWSAPI_PRODUCTION_ALLOWED='true',
    DATABASE_URL='postgresql://tester:placeholder@db.invalid/test?sslmode=require&channel_binding=require',
    CLOUDINARY_URL='cloudinary://12345:placeholder@samplecloud',
    NEWS_API_KEY='placeholder', GEMINI_API_KEY='', WEATHER_API_KEY='', YOUTUBE_API_KEY='',
)

import django
django.setup()
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management import call_command
from django.db import connection
from django.templatetags.static import static
from django.test import Client
from django.urls import reverse

assert not settings.DEBUG and not settings.NEWS_API_KEY
from news_app.services.news import news
assert settings.NEWS_PROVIDER == 'rss' and not settings.NEWSAPI_ENABLED
with patch('news_app.services.news.edition', return_value=[{'title': 'Offline fixture'}]) as rss:
    assert news()[0]['title'] == 'Offline fixture'
    rss.assert_called_once_with('')
assert HOST in settings.ALLOWED_HOSTS and 'https://' + HOST in settings.CSRF_TRUSTED_ORIGINS
assert settings.SESSION_COOKIE_SECURE and settings.CSRF_COOKIE_SECURE
assert connection.vendor == 'postgresql'
params = connection.get_connection_params()
assert params['sslmode'] == 'verify-full' and params['sslrootcert'] == certifi.where()
assert params['channel_binding'] == 'require'
assert reverse('google_callback') == '/accounts/google/login/callback/'
call_command('check', deploy=True)
call_command('collectstatic', interactive=False, verbosity=0)
client = Client(HTTP_HOST=HOST)
assert client.get('/healthz/').status_code == 301
assert client.get('/healthz/', HTTP_X_FORWARDED_PROTO='https').content == b'ok'
from news_app.services.rss import TOPICS
art = [f'news/{section}-{index}.svg' for section in ('general', 'india', 'international', *TOPICS)
       for index in (1, 2, 3)]
assert len(art) == 30
for asset in (*art, 'news-fallback.svg', 'global.css', 'global.js', 'cover.svg', 'broadcasts.js', 'broadcasts.css', 'admin/css/base.css'):
    url = static(asset)
    assert url != '/static/' + asset
    response = client.get(url, secure=True)
    assert response.status_code == 200, asset
    response.close()

def fake_upload(content, **options):
    assert options['overwrite'] is False and options['resource_type'] == 'image'
    return dict(public_id=options['public_id'])

with patch('news_app.storage.uploader.upload', side_effect=fake_upload) as upload:
    name = default_storage.save('blog_images/cover.png', ContentFile(b'mocked', name='cover.png'))
    upload.assert_called_once()
    url = default_storage.url(name)
    assert url.startswith('https://res.cloudinary.com/samplecloud/') and url.endswith(name)
    assert 'placeholder' not in url
assert connection.connection is None
print('Production checks passed without a database connection or live upload.')
