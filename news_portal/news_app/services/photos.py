"""Resolve publisher-hosted photos only with explicit publisher credit or matching Commons evidence."""
from hashlib import sha256
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
import json
import re
import time
from urllib.parse import quote, unquote

import requests
from django.core.cache import cache


# Individually reviewed Diff lead photographs, tied to both story and exact RSS URL.
DIFF_PHOTOS = json.loads(Path(__file__).with_name('diff_photos.json').read_text(encoding='utf8'))


class LeadImage(HTMLParser):
    src = None

    def handle_starttag(self, tag, attrs):
        if tag == 'img' and self.src is None:
            self.src = dict(attrs).get('src') or ''


def diff_photo(row, node):
    record = DIFF_PHOTOS.get(row['url'])
    if not record:
        return
    lead = LeadImage()
    lead.feed(node.findtext(ENCODED, '')[:180000])
    lead.close()
    if lead.src == record['image'] and lead.src.startswith('https://diff.wikimedia.org/wp-content/uploads/'):
        credit = dict(record, title=row['title'])
        row['image'] = credit.pop('image')
        row['photo'] = credit


MEDIA = '{http://search.yahoo.com/mrss/}'
ENCODED = '{http://purl.org/rss/1.0/modules/content/}encoded'
COMMONS = 'https://commons.wikimedia.org/wiki/'
API = 'https://commons.wikimedia.org/w/api.php'
UPLOAD = re.compile(r'https://globalvoices\.org/wp-content/uploads/\d{4}/\d{2}/[\w.,()~\u2013-]+\.(?:jpg|jpeg|webp|png)', re.I)
POST = re.compile(r'https://globalvoices\.org/\d{4}/\d\d/\d\d/[\w-]+/')
LICENSE = re.compile(r'https://creativecommons\.org/licenses/(by(?:-sa)?)/(2\.0|2\.5|3\.0|4\.0)(?:/deed\.[a-z-]+|/)?')
EXCLUDE = re.compile(r'permission|fair use|rights reserved|screenshot|screen shot|illustration|logo|'
                     r'graphic|cartoon|painting|collage|generated|stock photo|montage|composite', re.I)


def upload(value):
    value = unquote(value or '')
    return value if len(value) <= 600 and UPLOAD.fullmatch(value) and '..' not in value else ''


class Images(HTMLParser):
    """Bind links to the exact image's aria-describedby caption, never adjacent text."""
    def __init__(self):
        super().__init__()
        self.images = {}
        self.captions = {}
        self.active = None
        self.paragraph = None
        self.og = ''

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'meta' and a.get('property') == 'og:image':
            self.og = upload(a.get('content'))
        if tag == 'p':
            self.paragraph = ([], [])
        if tag == 'img' and (url := upload(a.get('src'))):
            self.images.setdefault(url, (a.get('aria-describedby'), (a.get('alt') or '')[:300],
                                         self.paragraph))
            if self.paragraph:
                self.paragraph[0].append(url)
        if tag == 'p' and 'wp-caption-text' in (a.get('class') or '').split() and a.get('id'):
            self.active = ([], [])
            self.captions[a['id']] = self.active
        if tag == 'a' and self.paragraph and self.paragraph[0]:
            self.paragraph[1].append(a.get('href') or '')
        if self.active and tag == 'a':
            self.active[0].append(a.get('href') or '')

    def handle_data(self, data):
        if self.active:
            self.active[1].append(data)

    def handle_endtag(self, tag):
        if tag == 'p':
            self.active = None
            self.paragraph = None

    def evidence(self, image):
        ref, alt, paragraph = self.images.get(image, (None, '', None))
        links, words = self.captions.get(ref, ([], []))
        # Some GV posts use an inline credit instead of a WordPress caption.
        # Require both the image's own alt credit and its enclosing paragraph link.
        own_license = 'https://creativecommons.org/licenses/by/3.0/'
        text = ' '.join(words)
        if ((paragraph == ([image], [own_license]) and 'Photo by Global Voices' in alt
             and own_license in alt and not ref)
                or (links == [own_license] and 'Photo by Global Voices' in text)):
            if not EXCLUDE.search(alt + text):
                return dict(url=image, alt=re.sub('<[^>]*>', '', alt).split('Photo by Global Voices')[0].strip(),
                            owner='Global Voices', license_url=own_license)
        files = {unquote(link[len(COMMONS):]).replace('_', ' ') for link in links
                 if link.startswith(COMMONS + 'File:')}
        licenses = {link.rstrip('/') for link in links if link.startswith('https://creativecommons.org/')}
        if len(files) != 1 or len(licenses) != 1:
            return None
        file = files.pop()
        license_match = LICENSE.fullmatch(licenses.pop())
        if (not license_match or len(file) > 240 or not re.fullmatch(r"File:[\w .,'()–-]+\.(?i:jpg|jpeg|webp|png)", file)
                or EXCLUDE.search(' '.join(words + [alt, file]))):
            return None
        family, version = license_match.groups()
        return dict(url=image, file=file, alt=alt, license_url=f'https://creativecommons.org/licenses/{family}/{version}/')


def candidates(node):
    images = Images()
    for tag in (ENCODED, 'description'):
        images.feed(node.findtext(tag, '')[:180000])
    images.close()
    urls = list(images.images)
    for tag in (MEDIA + 'content', MEDIA + 'thumbnail', 'enclosure'):
        for el in node.iter(tag):
            if (image := upload(el.get('url'))) and image not in urls:
                urls.append(image)
    # Only the lead image is eligible. Never borrow a later photo's attribution.
    return urls, images.evidence(urls[0]) if urls else None


def reject_redirect(response, **kwargs):
    if response.is_redirect:
        response.close()
        raise ValueError('Redirect refused')


def read(url, params=None):
    if url != API and not POST.fullmatch(url):
        raise ValueError('Untrusted metadata host or path')
    mime = 'application/json' if url == API else 'text/html'
    deadline = time.monotonic() + 4
    with requests.get(url, params=params, timeout=(1.5, 2.5), stream=True,
                      allow_redirects=False, hooks={'response': reject_redirect},
                      headers={'Accept-Encoding': 'identity',
                               'User-Agent': 'DailyUpdates/2.1 (https://dailyupdates-gydy.onrender.com/)'}) as response:
        if (response.status_code != 200 or response.headers.get('Content-Type', '').split(';')[0] != mime
                or response.headers.get('Content-Encoding', 'identity') != 'identity'):
            raise ValueError('Invalid metadata response')
        data = bytearray()
        for block in response.iter_content(16384):
            if len(data) + len(block) > 512 * 1024 or time.monotonic() > deadline:
                raise ValueError('Metadata limit')
            data.extend(block)
    return data.decode('utf-8')


def open_graph(article):
    # Only public dated posts. Respect Global Voices' ten-second crawl interval.
    if not POST.fullmatch(article):
        return None
    key = 'og:' + sha256(article.encode()).hexdigest()
    saved = cache.get(key)
    if saved is not None:
        return saved or None
    if not cache.add('gv:page:cooldown', True, 11):
        return None
    page = Images()
    page.feed(read(article))
    page.close()
    result = page.evidence(page.og) if page.og else None
    cache.set(key, result or {}, 86400)
    return result


def metadata(files):
    params = dict(action='query', format='json', formatversion=2, prop='imageinfo',
                  iiprop='extmetadata|mime', titles='|'.join(files),
                  iiextmetadatafilter='Artist|LicenseShortName|LicenseUrl|Attribution|Restrictions')
    pages = json.loads(read(API, params))['query']['pages']
    credits = {}
    for page in pages:
        if page.get('ns') != 6 or not page.get('imageinfo'):
            continue
        info = page['imageinfo'][0]
        values = {k: v['value'] for k, v in info['extmetadata'].items()}
        if (info['mime'] not in ('image/jpeg', 'image/webp', 'image/png')
                or values.get('Restrictions') != '' or values.get('Attribution')):
            continue
        license_url = values.get('LicenseUrl', '').rstrip('/') + '/'
        match = LICENSE.fullmatch(license_url)
        if not match:
            continue
        label = 'CC ' + match[1].upper() + ' ' + match[2]
        artist = ' '.join(unescape(re.sub('<[^>]*>', '', values.get('Artist', ''))).split())
        if (label != values.get('LicenseShortName') or not 0 < len(artist) <= 140
                or re.search('unknown|anonymous|<|>', artist, re.I)):
            continue
        title = page['title']
        if title == 'File:Traditional fishing festival 46.jpg' and artist == 'Azimronnie':
            artist = 'Azim Ronnie (Azimronnie)'
        if title == 'File:Pangolin brought to the Range office, KMTR AJTJ cropped.jpg':
            artist += ' (crop by B kimmel)'
        credits[title] = dict(author=artist, license=label, license_url=license_url,
                              source=COMMONS + quote(title.replace(' ', '_'), safe=':,()'))
    return credits


def verify(pairs):
    # One bounded batch per cold feed. No page load ever downloads photo bytes on Render.
    for row, candidate in pairs:
        if candidate.get('owner') == 'Global Voices':
            row['image'] = candidate['url']
            row['photo'] = dict(author=candidate['owner'], source=row['url'], title=row['title'],
                                alt=candidate['alt'], license='CC BY 3.0', license_url=candidate['license_url'])
    pairs = [(row, candidate) for row, candidate in pairs if 'file' in candidate]
    keys = {candidate['file']: 'commons:v1:' + sha256(candidate['file'].encode()).hexdigest()
            for row, candidate in pairs}
    if not keys:
        return
    cached = cache.get_many(keys.values())
    missing = [file for file, key in keys.items() if key not in cached][:12]
    if missing:
        try:
            found = metadata(missing)
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError, AttributeError, RecursionError):
            found = {}
        for title in missing:
            credit = found.get(title)
            cached[keys[title]] = credit
            cache.set(keys[title], credit or {}, 86400 if credit else 900)
    for row, candidate in pairs:
        credit = cached.get(keys[candidate['file']])
        if credit and credit['license_url'] == candidate['license_url']:
            row['image'] = candidate['url']
            row['photo'] = dict(credit, alt=candidate['alt'], title=candidate['file'][5:])
