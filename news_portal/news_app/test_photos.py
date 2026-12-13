import json
from unittest.mock import patch
from xml.etree.ElementTree import fromstring

import requests
from django.core.cache import cache
from django.test import TestCase, override_settings

from .services import photos, rss
from .services.news import news
from .test_rss import item

IMAGE = 'https://globalvoices.org/wp-content/uploads/2026/01/harbor-800x600.webp'
LICENSE = 'https://creativecommons.org/licenses/by-sa/4.0/'
FILE = 'File:Harbor.jpg'
SOURCE = photos.COMMONS + FILE
HTML = f"""<img src="{IMAGE}" aria-describedby="caption-attachment-9" alt="The harbor">
<p id="caption-attachment-9" class="wp-caption-text">Photo by
<a href="{SOURCE}">Harbor photographer</a> · <a href="{LICENSE}">CC BY-SA 4.0</a></p>"""
FEED = """<rss xmlns:dc="http://purl.org/dc/elements/1.1/"
    xmlns:content="http://purl.org/rss/1.0/modules/content/"
    xmlns:media="http://search.yahoo.com/mrss/"><channel>{}</channel></rss>"""


def story(extra=''):
    return FEED.format(item().replace('</item>', extra + '</item>')).encode()


def article(html=HTML):
    return story(f'<content:encoded><![CDATA[{html}]]></content:encoded>')


def response(**updates):
    tags = dict(LicenseShortName='CC BY-SA 4.0', LicenseUrl=LICENSE,
                Artist='<a>Harbor photographer</a>', Restrictions='')
    tags.update(updates)
    info = dict(mime='image/jpeg', extmetadata={k: {'value': v} for k, v in tags.items()})
    return json.dumps({'query': {'pages': [dict(title=FILE, ns=6, imageinfo=[info])]}})


@override_settings(NEWS_PROVIDER='rss', CACHES={'default': {
    'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'photo-test'}})
class PhotoTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.original_read = photos.read
        self.read = self.enterContext(patch.object(photos, 'read', return_value=response()))

    def test_all_rss_fields(self):
        for field in ('media:content', 'media:thumbnail', 'enclosure'):
            root = fromstring(story(f'<{field} url="{IMAGE}"/>'))
            self.assertEqual(photos.candidates(root.find('./channel/item')), ([IMAGE], None))
        for field in ('content:encoded', 'description'):
            root = fromstring(FEED.format(f'<item><{field}><![CDATA[{HTML}]]></{field}></item>'))
            urls, candidate = photos.candidates(root.find('./channel/item'))
            self.assertEqual(urls, [IMAGE])
            self.assertEqual(candidate['file'], FILE)

    def test_cold_then_cached_credits_and_public_shape(self):
        rows = rss.parse(article(), verify_images=True)
        self.assertEqual(rows[0]['image'], IMAGE)
        self.assertEqual(rows[0]['photo']['author'], 'Harbor photographer')
        self.assertEqual(rows, rss.parse(article(), verify_images=True))
        self.read.assert_called_once()
        self.assertEqual(self.read.call_args.args[0], photos.API)
        with patch.object(rss, 'download', return_value=rows):
            public = news('health')[0]
            self.assertEqual(len(public), 8)
            self.assertNotIn('photo', public)
            self.assertEqual(public['image'], IMAGE)
            self.assertEqual(news('health', credits=True)[0]['photo']['source'], SOURCE)

    def test_image_credits_and_original_links_on_all_surfaces(self):
        rows = rss.parse(article(), verify_images=True)
        with patch.object(rss, 'download', return_value=rows), patch('news_app.views.guide', return_value={}):
            for path in ['/', '/?q=Headline', '/category/health/', '/stories']:
                page = self.client.get(path)
                count = 3 if path in ('/', '/?q=Headline') else 1
                self.assertContains(page, f'src="{IMAGE}"', count=count)
                self.assertContains(page, f'href="{SOURCE}"', count=count)
                self.assertContains(page, f'href="{LICENSE}"', count=count)
                self.assertContains(page, 'Harbor photographer')
                self.assertContains(page, rows[0]['url'])

    def test_deny_unclear_rights_and_wrong_photo(self):
        for html in [HTML.replace('Photo by', 'Used with permission by'),
                     HTML.replace('Photo by', 'Screenshot by'), HTML.replace('caption-attachment-9', 'other', 1),
                     HTML.replace('by-sa/', 'by-nc/'), HTML.replace(SOURCE, 'https://example.org/'),
                     f'<img src="{IMAGE.replace("harbor", "different")}">' + HTML]:
            self.assertEqual(rss.parse(article(html), verify_images=True)[0]['image'],
                             '/static/news-fallback.svg')
        self.read.assert_not_called()

    def test_restricted_missing_or_mismatched_metadata(self):
        for fields in [dict(Restrictions='personality rights'), dict(Artist=''),
                       dict(LicenseUrl=LICENSE.replace('by-sa', 'by'), LicenseShortName='CC BY 4.0'),
                       dict(Attribution='Special instructions')]:
            cache.clear()
            self.read.return_value = response(**fields)
            self.assertNotIn('photo', rss.parse(article(), verify_images=True)[0])
        cache.clear()
        self.read.side_effect = requests.Timeout()
        self.assertNotIn('photo', rss.parse(article(), verify_images=True)[0])

    def test_og_requires_matching_photo_credit_and_is_cached(self):
        self.read.side_effect = [f'<meta property="og:image" content="{IMAGE}">' + HTML, response()]
        for _ in range(2):
            self.assertEqual(rss.parse(story(), verify_images=True)[0]['image'], IMAGE)
        self.assertEqual(self.read.call_count, 2)
        cache.clear()
        self.read.side_effect = [f'<meta property="og:image" content="{IMAGE}">']
        self.assertNotIn('photo', rss.parse(story(), verify_images=True)[0])

    def test_inline_global_voices_photo_license(self):
        license_url = 'https://creativecommons.org/licenses/by/3.0/'
        html = (f'<p><img src="{IMAGE}" alt="Harbor. Photo by Global Voices {license_url}">'
                f'Photo by Global Voices (<a href="{license_url}">CC BY 3.0</a>)</p>')
        row = rss.parse(article(html), verify_images=True)[0]
        self.assertEqual(row['image'], IMAGE)
        self.assertEqual(row['photo']['license'], 'CC BY 3.0')
        self.assertEqual(row['photo']['source'], row['url'])
        self.assertNotIn('photo', rss.parse(article(html.replace('Photo by', 'Courtesy of')),
                                           verify_images=True)[0])
        self.read.assert_not_called()

    def test_metadata_security_limits(self):
        with patch.object(photos.requests, 'get') as get:
            response = get.return_value.__enter__.return_value
            response.headers = {'Content-Type': 'application/json'}
            for status, body in [(302, b'{}'), (200, b'x' * (512 * 1024 + 1))]:
                response.status_code = status
                response.iter_content.return_value = [body]
                with self.assertRaises(ValueError):
                    self.original_read(photos.API)
            self.assertFalse(get.call_args.kwargs['allow_redirects'])
            self.assertTrue(get.call_args.kwargs['timeout'])

    def test_unsafe_targets(self):
        for url in ['http://127.0.0.1/a.jpg', 'https://globalvoices.org@evil.org/a.jpg',
                    IMAGE + '?secret=1', IMAGE.replace('harbor', '%2e%2e%2f'),
                    IMAGE.replace('webp', 'svg'), IMAGE.replace('globalvoices.org', 'globalvoices.org.evil')]:
            self.assertEqual(photos.upload(url), '')
            self.assertIsNone(photos.open_graph(url))
        self.read.assert_not_called()
