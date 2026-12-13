"""Global Voices English RSS. Only attributed feed metadata may reach Gemini."""
import hashlib
import re
import time
from datetime import timezone
from email.utils import parsedate_to_datetime
from html import unescape
from xml.etree.ElementTree import ParseError

import requests
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException
from django.core.cache import cache

from .diagnostics import report

BASE = 'https://globalvoices.org/'
WORLD = BASE + 'feed/'
INDIA = BASE + '-/world/south-asia/india/feed/'
TOPICS = {
    'technology': 'technology', 'business': 'economics-business',
    'sports': 'sport', 'entertainment': 'film', 'science': 'science',
    'health': 'health', 'politics': 'politics',
}
FEEDS = {'': (WORLD, INDIA), 'general': (WORLD, INDIA)}
for topic, slug in TOPICS.items():
    FEEDS[topic] = (BASE + '-/topics/' + slug + '/feed/',)
FEEDS['entertainment'] += (BASE + '-/topics/music/feed/',)
ALLOWED = frozenset(url for group in FEEDS.values() for url in group)
ARTICLE = re.compile(r'https://globalvoices\.org/\d{4}/\d\d/\d\d/[\w%-]+/')
MAX_BYTES = 768 * 1024
CREATOR = '{http://purl.org/dc/elements/1.1/}creator'


def plain(value):
    # Keep plain text only. Django autoescaping and JS textContent remain mandatory.
    return ' '.join(re.sub(r'<[^<>]*>', ' ', unescape(value or '')).split())


def parse(body):
    root = ElementTree.fromstring(body, forbid_dtd=True)
    rows = []
    for node in root.findall('./channel/item')[:40]:
        url = node.findtext('link', '').strip()
        author = plain(node.findtext(CREATOR))
        title = plain(node.findtext('title'))
        description = plain(node.findtext('description'))
        if not (ARTICLE.fullmatch(url) and len(url) <= 1024 and
                0 < len(author) <= 150 and 0 < len(title) <= 350 and
                0 < len(description) <= 1500):
            continue
        # Skip explicit exceptions and partner republications. Never use body/media.
        content = node.findtext('{http://purl.org/rss/1.0/modules/content/}encoded', '')
        if re.search(r'all rights reserved|republished (?:here |from )|used with permission of the author|'
                     r'creativecommons.org/licenses/(?!by/)', content + description, re.I):
            continue
        try:
            date = parsedate_to_datetime(node.findtext('pubDate', '')[:100])
            if date.tzinfo is None:
                continue
            date = date.astimezone(timezone.utc)
        except (ValueError, OverflowError, TypeError, IndexError):
            continue
        rows.append(dict(id=hashlib.sha256(url.encode()).hexdigest(), title=title,
                         description=description, image='/static/cover.svg',
                         publisher='Global Voices · ' + author, url=url,
                         date=date.isoformat(' ', timespec='seconds')[:19]))
    return rows


def reject_redirect(response, **kwargs):
    # Requests can consume the redirect body to prepare Response.next even
    # with redirects disabled. Reject it before that unbounded read.
    if response.is_redirect:
        response.close()
        raise ValueError('Redirect refused')


def download(url):
    if url not in ALLOWED:
        raise ValueError('Unknown feed')
    deadline = time.monotonic() + 8
    with requests.get(url, stream=True, timeout=(2, 4), allow_redirects=False,
                      hooks={'response': reject_redirect}, headers={'Accept-Encoding': 'identity'}) as response:
        mime = response.headers.get('Content-Type', '').partition(';')[0].lower().strip()
        if (response.status_code != 200 or mime not in ('application/rss+xml', 'application/xml', 'text/xml')
                or response.headers.get('Content-Encoding', 'identity') != 'identity'):
            raise ValueError('Invalid RSS response')
        body = bytearray()
        for chunk in response.iter_content(16384):
            if len(body) + len(chunk) > MAX_BYTES or time.monotonic() > deadline:
                raise ValueError('Feed exceeds limits')
            body.extend(chunk)
    return parse(bytes(body))


def feed(url):
    key = 'rss:v1:' + url
    rows = cache.get(key)
    if rows is not None:
        return rows
    stale = cache.get(key + ':last', [])
    if not cache.add(key + ':busy', True, 20):
        return stale
    try:
        try:
            rows = download(url)
        except requests.RequestException:
            report('rss', 'upstream_failure')
            rows = []
        except (ValueError, ParseError, DefusedXmlException, LookupError):
            report('rss', 'invalid_response')
            rows = []
        if rows:
            cache.set(key + ':last', rows, 21600)
        cache.set(key, rows or stale, 3600 if rows else 300)
        return rows or stale
    finally:
        cache.delete(key + ':busy')


def edition(category):
    rows = [row for url in FEEDS.get(category, ()) for row in feed(url)]
    seen_urls, seen_titles, result = set(), set(), []
    for row in sorted(rows, key=lambda r: r['date'], reverse=True):
        title = row['title'].casefold()
        if row['url'] in seen_urls or title in seen_titles:
            continue
        seen_urls.add(row['url'])
        seen_titles.add(title)
        item = dict(row, category=category or 'Top news', date=row['date'][:16])
        result.append(item)
    if result:
        articles = {'rss:article:' + a['id']: a for a in result}
        cached = cache.get_many(articles.keys())
        changed = {k: v for k, v in articles.items() if cached.get(k) != v}
        if changed:
            cache.set_many(changed, 7200)
    return result
