"""DailyUpdates development and Render settings."""
import os
import certifi
from pathlib import Path
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ON_RENDER = bool(os.getenv('RENDER_EXTERNAL_HOSTNAME')) or os.getenv('RENDER') == 'true'
if not ON_RENDER:
    load_dotenv(BASE_DIR / '.env')


def values(name, default=''):
    return [part.strip() for part in os.getenv(name, default).split(',') if part.strip()]


DEBUG = not ON_RENDER and os.getenv('DEBUG', 'true').lower() == 'true'
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY') or (get_random_secret_key() if DEBUG else '')
ALLOWED_HOSTS = values('ALLOWED_HOSTS', 'localhost,127.0.0.1' if DEBUG else '')
CSRF_TRUSTED_ORIGINS = values('CSRF_TRUSTED_ORIGINS')
render_host = os.getenv('RENDER_EXTERNAL_HOSTNAME')
if render_host:
    ALLOWED_HOSTS.append(render_host)
    CSRF_TRUSTED_ORIGINS.append('https://' + render_host)

if not DEBUG:
    if len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 5 or SECRET_KEY.startswith('django-insecure-'):
        raise ImproperlyConfigured('Set a strong DJANGO_SECRET_KEY of at least 50 characters.')
    if not ALLOWED_HOSTS or any('*' in host or '/' in host or host.startswith('.') for host in ALLOWED_HOSTS):
        raise ImproperlyConfigured('Set explicit ALLOWED_HOSTS or RENDER_EXTERNAL_HOSTNAME.')
    if any(not origin.startswith('https://') or '*' in origin for origin in CSRF_TRUSTED_ORIGINS):
        raise ImproperlyConfigured('Use explicit HTTPS origins in CSRF_TRUSTED_ORIGINS.')
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 3600
    SECURE_HSTS_INCLUDE_SUBDOMAINS = False
    SECURE_HSTS_PRELOAD = False
    SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'
    if ON_RENDER:
        SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
GEMINI_MODEL = os.getenv('GEMINI_MODEL')
# Production always uses RSS, including hosts with legacy NewsAPI flags.
NEWSAPI_ENABLED = DEBUG and os.getenv('NEWS_PROVIDER', 'rss').lower() == 'newsapi'
NEWS_PROVIDER = 'newsapi' if NEWSAPI_ENABLED else 'rss'
NEWS_API_KEY = os.getenv('NEWS_API_KEY') if NEWSAPI_ENABLED else None
WEATHER_API_KEY = os.getenv('WEATHER_API_KEY')
AI_SESSION = int(os.getenv('AI_SESSION',4))
AI_IP = int(os.getenv('AI_IP',8))
AI_DAILY = int(os.getenv('AI_DAILY',20))
AI_INPUT = int(os.getenv('AI_INPUT',500))
AI_OUTPUT = int(os.getenv('AI_OUTPUT',600))
AI_TIMEOUT = int(os.getenv('AI_TIMEOUT',15000))
CACHE_URL = os.getenv('CACHE_URL')
if CACHE_URL:
    if not DEBUG and not CACHE_URL.startswith('rediss://'):
        raise ImproperlyConfigured('Use a private TLS Redis URL for CACHE_URL.')
    CACHES = {'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': CACHE_URL,
        'KEY_PREFIX': 'dailyupdates',
        'OPTIONS': {'socket_timeout': 4, 'socket_connect_timeout': 4},
    }}

# Application definition

SITE_ID = int(os.getenv('SITE_ID', 2 if DEBUG else 1))

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'news_app',
    "django.contrib.sites",
    'allauth',
    'allauth.account',
    'allauth.socialaccount',
    'allauth.socialaccount.providers.google',
]

SOCIALACCOUNT_PROVIDERS = {
    "google": {
        "SCOPE": [
            "profile",
            "email",
        ],
        "AUTH_PARAMS": {"access_type": "online"},
    }
}

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',

    'allauth.account.middleware.AccountMiddleware',

]

ROOT_URLCONF = 'news_portal.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'Template'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'news_app.views.layout',
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'news_portal.wsgi.application'


# Database
# https://docs.djangoproject.com/en/5.1/ref/settings/#databases

if DEBUG:
    DATABASES = {'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }}
else:
    import dj_database_url

    database_url = os.getenv('DATABASE_URL', '')
    if urlsplit(database_url).scheme not in ('postgres', 'postgresql'):
        raise ImproperlyConfigured('Production requires a PostgreSQL DATABASE_URL.')
    try:
        db = dj_database_url.parse(database_url, conn_max_age=0)
        
    except (ValueError, TypeError):
        raise ImproperlyConfigured('Invalid DATABASE_URL.') from None

    if not all(db.get(k) for k in ('HOST', 'NAME', 'USER', 'PASSWORD')):
        raise ImproperlyConfigured('Incomplete PostgreSQL connection details.')

    db['DISABLE_SERVER_SIDE_CURSORS'] = True

    db.setdefault('OPTIONS', {}).update(
        sslmode='verify-full',
        sslrootcert=certifi.where(),
        connect_timeout=10
    )

    DATABASES = {'default': db}

    cloud = urlsplit(os.getenv('CLOUDINARY_URL', ''))
    if cloud.scheme != 'cloudinary' or not all((cloud.hostname, cloud.username, cloud.password)):
        raise ImproperlyConfigured('Production requires CLOUDINARY_URL.')


AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/5.1/topics/i18n/

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'UTC'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.1/howto/static-files/

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
if not DEBUG:
    MIDDLEWARE.insert(1, 'whitenoise.middleware.WhiteNoiseMiddleware')
    STORAGES = {
        'default': {'BACKEND': 'news_app.storage.CloudinaryImages'},
        'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
    }
    ACCOUNT_DEFAULT_HTTP_PROTOCOL = 'https'
MEDIA_URL = '/Statics/'
MEDIA_ROOT= os.path.join(BASE_DIR,'Statics')


# Default primary key field type
# https://docs.djangoproject.com/en/5.1/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

AUTHENTICATION_BACKENDS = (
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
)

SOCIALACCOUNT_AUTO_SIGNUP = True
SOCIALACCOUNT_LOGIN_ON_GET = False
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG


LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/"

YOUTUBE_API_KEY = os.getenv('YOUTUBE_API_KEY')
YOUTUBE_DAILY_SEARCHES = int(os.getenv('YOUTUBE_DAILY_SEARCHES', 78))
YOUTUBE_DAILY_REQUESTS = int(os.getenv('YOUTUBE_DAILY_REQUESTS', 900))
YOUTUBE_CHANNEL_FILE = BASE_DIR / 'youtube_channels.txt'
YOUTUBE_STATE_DIR = BASE_DIR / '.youtube'

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'loggers': {
        'django.request': {
            'handlers': ['console'],
            'level': 'ERROR',
            'propagate': False,
        },
        'django.security.csrf': {
            'handlers': ['console'],
            'level': 'WARNING',
            'propagate': False,
        },
    },
}