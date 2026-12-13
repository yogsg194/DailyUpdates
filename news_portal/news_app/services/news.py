import hashlib
import requests
from django.conf import settings
from django.templatetags.static import static
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator

from .diagnostics import report
from .rss import edition

CATEGORIES = 'technology business sports entertainment science health general politics india international'.split()
validate_url = URLValidator(schemes=['https', 'http'])


def digest(value):
    return hashlib.sha256(str(value).encode()).hexdigest()


def safe(value):
    try:
        validate_url(value)
        return value if not any(x in value for x in ('@', chr(92))) else ''
    except (ValidationError, TypeError):
        return ''


def fetch(url, params, headers=None):
    provider = 'newsapi' if url.startswith('https://newsapi.org/') else 'weather'
    response = None
    try:
        response = requests.get(url, params=params, headers=headers, timeout=6, allow_redirects=False)
        response.raise_for_status()
        data = response.json()
        if isinstance(data, dict) and 'error' not in data:
            return data
        report(provider, 'invalid_response', response.status_code)
    except requests.Timeout:
        report(provider, 'timeout')
    except (requests.RequestException, ValueError):
        report(provider, 'upstream_failure', getattr(response, 'status_code', None))
    return {}


def news(category='', *, credits=False):
    if settings.NEWS_PROVIDER == 'rss':
        return edition(category, credits=True) if credits else edition(category)
    if not settings.NEWSAPI_ENABLED:
        report('newsapi', 'production_disabled')
        return []
    key = 'newsapi:v3:edition:' + category
    result = cache.get(key)
    if result is None and not settings.NEWS_API_KEY:
        report('newsapi', 'missing_config')
    if result is not None or not settings.NEWS_API_KEY:
        return result or []
    params = dict(country='us', pageSize=20)
    if category in ('politics', 'india', 'international'):
        params['q'] = category
    elif category:
        params['category'] = category
    data = fetch('https://newsapi.org/v2/top-headlines', params, {'X-Api-Key': settings.NEWS_API_KEY})
    result = []
    rows = data.get('articles')
    for row in rows if isinstance(rows,list) else []:
        if not isinstance(row, dict) or not safe(row.get('url')) or not row.get('title'):
            continue
        if not all(isinstance(row.get(k) or '',str) for k in ('title','description','publishedAt')):
            continue
        source = row.get('source')
        item = dict(title=row['title'], description=row.get('description') or '',
                    image=static('news-fallback.svg'),
                    publisher=source.get('name') if isinstance(source, dict) else '',
                    date=(row.get('publishedAt') or '')[:16].replace('T',' '),
                    category=category or 'Top news', url=row['url'])
        item['id'] = digest(row['url'])
        result.append(item)
    cache.set(key, result, 1800 if result else 90)
    return result


def forecast(city):
    key = 'forecast:' + digest(city.lower())
    data = cache.get(key)
    if data is None and not settings.WEATHER_API_KEY:
        report('weather', 'missing_config')
    if data is None and settings.WEATHER_API_KEY and 0 < len(city) <= 90:
        data = fetch('https://api.weatherapi.com/v1/forecast.json',
                     dict(key=settings.WEATHER_API_KEY, q=city, days=7))
        cache.set(key, data, 900 if 'current' in data else 60)
    return data or {}
