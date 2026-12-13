from unittest.mock import patch

import requests
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings

from .services import rss
from .services.news import CATEGORIES, news


def item(slug='story', title='Headline', date='01 Jan 2026 11:00:00 +0530'):
    return f"""<item><title>{title}</title><dc:creator>Writer</dc:creator>
    <link>https://globalvoices.org/2026/01/01/{slug}/</link>
    <description><![CDATA[<b>Feed</b> excerpt]]></description>
    <pubDate>{date}</pubDate></item>"""


def xml(items):
    return (f'<rss xmlns:dc="http://purl.org/dc/elements/1.1/"><channel>'
            f'{items}</channel></rss>').encode()


@override_settings(DEBUG=False, NEWS_PROVIDER='rss', NEWS_API_KEY=None, NEWSAPI_ENABLED=False,
                   CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
                                       'LOCATION': 'rss-tests'}})
class RssTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        http = patch('news_app.services.rss.requests.get')
        self.get = http.start()
        self.enterContext(patch('news_app.services.photos.open_graph', return_value=None))
        self.addCleanup(http.stop)
        self.response = self.get.return_value.__enter__.return_value
        self.response.status_code = 200
        self.response.headers = {'Content-Type': 'application/rss+xml; charset=UTF-8'}
        self.response.iter_content.return_value = [xml(item())]

    def test_production_without_key(self):
        story, = news()
        self.assertEqual(set(story), set('id title description image publisher date category url'.split()))
        self.assertEqual(story['description'], 'Feed excerpt')
        self.assertEqual(story['date'], '2026-01-01 05:30')
        self.assertIn('Writer', story['publisher'])
        self.assertEqual(story['image'], '/static/news-fallback.svg')
        self.assertEqual(cache.get('rss:article:' + story['id']), story)
        self.assertEqual(news(), [story])
        self.assertCountEqual([c.args[0] for c in self.get.call_args_list], rss.FEEDS[''])
        self.assertFalse(self.get.call_args.kwargs['allow_redirects'])
        self.assertTrue(self.get.call_args.kwargs['timeout'])

    def test_topics(self):
        for category in CATEGORIES:
            self.assertEqual(news(category)[0]['category'], category)
        self.assertEqual(news('http://localhost/'), [])
        with self.assertRaises(ValueError):
            rss.download('http://localhost/')
        self.assertEqual({c.args[0] for c in self.get.call_args_list}, set(rss.ALLOWED))

    def test_sort_and_deduplicate(self):
        self.response.iter_content.return_value = [xml(
            item() + item('other', 'headline') + item('story', 'Changed') +
            item('later', 'Latest', '01 Jan 2026 06:00:00 GMT') + item('bad', 'Bad', 'invalid'))]
        self.assertEqual([a['title'] for a in news()], ['Latest', 'Headline'])

    def test_reject_unsafe_or_uncredited_items(self):
        for bad in (item().replace('globalvoices.org', 'globalvoices.org.evil.org'),
                    item().replace('Writer', ''), item().replace('excerpt', 'All rights reserved'),
                    item('../admin'), item().replace('https://globalvoices.org', 'javascript:alert(1)')):
            self.assertEqual(rss.parse(xml(bad)), [])

    def test_invalid_and_negative_cache(self):
        for status, body in [(302, xml(item())), (500, b''), (200, b'<rss>'),
                             (200, b'<!DOCTYPE rss [<!ENTITY a "bad">]>' + xml(item())),
                             (200, b' ' * rss.MAX_BYTES + xml(item()))]:
            cache.clear()
            self.get.reset_mock()
            self.response.status_code = status
            self.response.iter_content.return_value = [body]
            self.assertEqual(news('health'), [])
            self.assertEqual(news('health'), [])
            self.get.assert_called_once()
        cache.clear()
        self.response.headers = {'Content-Type': 'text/html'}
        self.response.iter_content.return_value = [xml(item())]
        self.assertEqual(news('health'), [])

    def test_stale_and_partial_failure(self):
        def partial(url, **kwargs):
            if url != rss.INDIA:
                raise requests.Timeout()
            return self.get.return_value

        self.get.side_effect = partial
        previous = news()
        self.assertTrue(previous)
        cache.delete('rss:v4:' + rss.INDIA)
        self.get.side_effect = requests.Timeout()
        self.assertEqual(news(), previous)
        self.assertEqual(self.get.call_count, 4)
