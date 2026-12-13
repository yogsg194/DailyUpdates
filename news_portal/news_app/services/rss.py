"""Bounded, publisher-specific RSS ingestion."""
import hashlib
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timezone
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.parse import urlsplit
from xml.etree.ElementTree import ParseError

import requests
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException
from django.core.cache import cache
from django.templatetags.static import static

from . import photos
from .diagnostics import report
from .publishers import DIFF, ALLOWED, FEEDS, WORLD, INDIA, TOPICS

POOL = ThreadPoolExecutor(max_workers=3, thread_name_prefix='feeds')
ARTICLE = re.compile(r'/\d{4}/\d\d/\d\d/[\w%-]+/?')
MAX_BYTES = 768 * 1024
CREATOR = '{http://purl.org/dc/elements/1.1/}creator'


def plain(value):
    # Keep plain text only. Django autoescaping and JS textContent remain mandatory.
    return ' '.join(re.sub(r'<[^<>]*>', ' ', unescape(value or '')).split())


def canonical(value, publisher):
    if len(value) > 1024 or not value.startswith(publisher.website):
        return ''
    path = urlsplit(value).path
    if not ARTICLE.fullmatch(path) or re.search(r'%(?![0-9a-fA-F]{2})|%(?:2f|5c|2e)', path, re.I):
        return ''
    return publisher.website.rstrip('/') + path.rstrip('/') + '/'


def parse(body, feed_url=WORLD, *, verify_images=False):
    pending = []
    checked_page = False
    publisher = ALLOWED[feed_url]
    root = ElementTree.fromstring(body, forbid_dtd=True)
    rows = []
    for node in root.findall('./channel/item')[:40]:
        url = canonical(node.findtext('link', '').strip(), publisher)
        author = plain(node.findtext(CREATOR))
        title = plain(node.findtext('title'))
        description = plain(node.findtext('description'))
        if not (url and publisher.excerpts and
                0 < len(author) <= 150 and 0 < len(title) <= 350 and
                0 < len(description) <= 1500):
            continue
        # Photo license links govern the captioned image, not the article text.
        content = node.findtext('{http://purl.org/rss/1.0/modules/content/}encoded', '')
        content = re.sub(r'<p\b[^>]*\bclass=["\']wp-caption-text["\'][^>]*>.*?</p>', '', content,
                         flags=re.I | re.S)
        if re.search(r'all rights reserved|republished (?:here |from )|used with permission of the author|'
                     r'creativecommons.org/licenses/(?!by/|by-sa/4.0/)', content + description, re.I):
            continue
        if publisher.ai and 'creativecommons.org/licenses/by-sa/' in content.lower():
            continue
        try:
            date = parsedate_to_datetime(node.findtext('pubDate', '')[:100])
            if date.tzinfo is None:
                continue
            date = date.astimezone(timezone.utc)
        except (ValueError, OverflowError, TypeError, IndexError):
            continue
        ref = hashlib.sha256(url.encode()).hexdigest()
        rows.append(dict(id=ref, title=title,
                         description=description, image=static('news-fallback.svg'),
                         publisher=publisher.name + ' · ' + author, url=url,
                         date=date.isoformat(' ', timespec='seconds')[:19]))
        if verify_images and publisher.images:
            try:
                if publisher.website == DIFF:
                    photos.diff_photo(rows[-1], node)
                    continue
                images, candidate = photos.candidates(node)
                if not images and not checked_page:
                    checked_page = True
                    candidate = photos.open_graph(url)
                if candidate:
                    pending.append((rows[-1], candidate))
            except (requests.RequestException, ValueError, AssertionError, RecursionError):
                report('rss', 'invalid_response')
    photos.verify(pending)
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
    return parse(bytes(body), url, verify_images=True)


def feed(url):
    key = 'rss:v4:' + url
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


def edition(category, *, credits=False):
    urls = FEEDS.get(category, ())
    if not urls:
        return []
    keys = ['rss:v4:' + url for url in urls]
    warm = cache.get_many(keys)
    pending = {key: POOL.submit(feed, url) for key, url in zip(keys, urls) if key not in warm}
    deadline = time.monotonic() + 10
    rows = []
    for key in keys:
        if key in warm:
            rows.extend(warm[key])
        else:
            try:
                rows.extend(pending[key].result(timeout=max(0, deadline - time.monotonic())))
            except TimeoutError:
                pending[key].cancel()
                rows.extend(cache.get(key + ':last', []))
                report('rss', 'timeout')
    seen_urls, seen_titles, result = set(), set(), []
    for row in sorted(rows, key=lambda r: r['date'], reverse=True):
        title = re.sub(r'[\W_]+', '', row['title'].casefold()) or row['title']
        if row['url'] in seen_urls or title in seen_titles:
            continue
        seen_urls.add(row['url'])
        seen_titles.add(title)
        item = dict(row, category=category or 'Top news', date=row['date'][:16])
        result.append(item)
    photographs = {a['id']: a.pop('photo', None) for a in result}
    if result:
        articles = {'rss:article:' + a['id']: a for a in result}
        cached = cache.get_many(articles.keys())
        changed = {k: v for k, v in articles.items() if cached.get(k) != v}
        if changed:
            cache.set_many(changed, 7200)
    if credits:
        for article in result:
            article['photo'] = photographs[article['id']]
    return result
