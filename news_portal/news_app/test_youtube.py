import tempfile
from pathlib import Path
from unittest.mock import Mock, patch
from django.core.cache import cache

import requests
from django.core.files import locks
from django.test import TestCase, override_settings

from .models import LiveStream
from .services import youtube_service as yt


@override_settings(YOUTUBE_API_KEY='mock-key', YOUTUBE_DAILY_SEARCHES=78,
                   YOUTUBE_DAILY_REQUESTS=900, NEWS_PROVIDER='newsapi', NEWS_API_KEY='')
class Broadcasts(TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        directory = Path(tmp.name)
        config = override_settings(YOUTUBE_STATE_DIR=directory, CACHE_URL='')
        config.enable()
        self.addCleanup(config.disable)
        self.directory = directory
        self.channels = list(yt.channels())
        self.ids = {c: f'{n:011d}' for n,c in enumerate(self.channels)}
        self.records = {
            vid: dict(id=vid, snippet=dict(channelId=cid, title='Test broadcast',
                      channelTitle='Test channel', liveBroadcastContent='live',
                      thumbnails={'high':{'url':f'https://i.ytimg.com/vi/{vid}/hqdefault.jpg'}}),
                      status=dict(privacyStatus='public', embeddable=True),
                      liveStreamingDetails={'actualStartTime':'2026-01-01T00:00:00Z'})
            for cid, vid in self.ids.items()}
        api = patch.object(yt.requests, 'get', side_effect=self.respond)
        self.http = api.start()
        self.addCleanup(api.stop)

    def respond(self, url, params, **kwargs):
        response = Mock(status_code=200)
        if url.endswith('/search'):
            cid = params['channelId']
            items = [dict(id=dict(videoId=self.ids[cid]),snippet=dict(channelId=cid))]
        else:
            items = [self.records[i] for i in params['id'].split(',') if i in self.records]
        response.json.return_value = {'items':items}
        return response

    def update(self, manual=False):
        response = self.client.post('/live/update/',{'manual':'1' if manual else '0'})
        self.assertNotContains(response,'mock-key')
        return response.json()

    def test_discovery_and_cache(self):
        self.assertEqual(len(self.channels),13)
        self.assertEqual(yt.schedule(13),(14400,106))
        self.assertContains(self.client.get('/live/'),'tv-list',html=False)
        self.http.assert_not_called()
        first = self.update()
        self.assertTrue(first['fresh'])
        self.assertEqual(len(first['rows']),13)
        self.assertEqual(self.http.call_count,14)
        for call in self.http.call_args_list[:-1]:
            params = call.kwargs['params']
            self.assertIn(params['channelId'],self.channels)
            self.assertNotIn('q',params)
            self.assertEqual(params['videoEmbeddable'],'true')
        self.assertFalse(self.update()['fresh'])
        self.assertEqual(self.http.call_count,14)
        self.assertContains(self.client.get('/live/'),'youtube-nocookie.com/embed/',count=1)
        self.assertNotContains(self.client.get('/'),'<iframe')

    def test_recheck_batch(self):
        first = self.update()
        state = yt.read_state()
        state['next_check'] = 0
        yt.save(state)
        self.records.clear()
        self.assertEqual(self.update()['rows'],[])
        self.assertEqual(self.http.call_count,15)
        self.assertTrue(first['rows'])

    def test_untrusted_and_offline(self):
        a,b,c,d,e,f,g = list(self.records.values())[:7]
        a['snippet']['channelId'] = self.channels[1]
        b['snippet']['liveBroadcastContent'] = 'upcoming'
        c['status']['embeddable'] = False
        d['status']['privacyStatus'] = 'private'
        e['liveStreamingDetails']['actualEndTime'] = 'ended'
        f['liveStreamingDetails'].clear()
        g['snippet']['thumbnails']['high']['url'] = 'https://example.org/untrusted.jpg'
        self.ids[self.channels[7]] = '../invalid!'
        rows = self.update()['rows']
        self.assertEqual(len(rows),6)
        self.assertEqual(rows[0]['thumbnail'],'')

    def test_quota(self):
        self.http.side_effect = None
        self.http.return_value = Mock(status_code=403,text='quotaExceeded')
        self.assertIn('allowance',self.update()['notice'])
        calls = self.http.call_count
        self.assertFalse(self.update()['fresh'])
        self.assertEqual(calls,self.http.call_count)

    @override_settings(YOUTUBE_DAILY_REQUESTS=5)
    def test_low_budget(self):
        self.assertIn('allowance',self.update()['notice'])
        self.http.assert_not_called()

    def test_timeout_keeps_saved_results(self):
        first = self.update()
        state = yt.read_state()
        state['next_check'] = 0
        yt.save(state)
        self.http.side_effect = requests.Timeout()
        saved = self.update()
        self.assertFalse(saved['fresh'])
        self.assertEqual([r['video'] for r in saved['rows']],[r['video'] for r in first['rows']])
        self.assertTrue(all(r['status']=='previous' for r in saved['rows']))
        self.assertIn('temporarily',saved['notice'])

    def test_manual_rate_limit(self):
        self.update(True)
        self.assertIn('limited',self.update(True)['notice'])
        self.assertEqual(self.http.call_count,14)

    def test_duplicate_refresh(self):
        with (self.directory/'writer.lock').open('a+b') as handle:
            self.assertTrue(locks.lock(handle,locks.LOCK_EX | locks.LOCK_NB))
            self.assertIn('Another viewer',self.update()['notice'])
            self.http.assert_not_called()

    @override_settings(YOUTUBE_API_KEY='')
    def test_manual_fallback(self):
        LiveStream.objects.create(title='Bad',embed_code='https://example.org/embed/abcdefghijk')
        LiveStream.objects.create(title='Valid',embed_code='<iframe src="https://www.youtube.com/embed/abcdefghijk" onload="bad()">')
        data = self.update()
        self.assertFalse(data['fresh'])
        self.assertEqual([r['name'] for r in data['rows']],['Valid'])
        self.assertNotContains(self.client.get('/live/'),'bad()')
        self.http.assert_not_called()

    def test_empty_search_preserves_timestamp(self):
        self.http.side_effect = None
        self.http.return_value.json.return_value = {'items':[]}
        first = self.update()
        self.assertEqual(first['rows'],[])
        self.assertFalse(first['fresh'])
        self.assertEqual(first['checked'], self.update()['checked'])
        self.assertEqual(self.http.call_count,13)

    def test_configuration(self):
        path = self.directory/'channels.txt'
        path.write_text('# comment\ninvalid | English | Fake\n'+self.channels[0]+' | Hindi | Station')
        with override_settings(YOUTUBE_CHANNEL_FILE=path):
            self.assertEqual(yt.channels(),{self.channels[0]:('Hindi','Station')})
            self.assertEqual(len(self.update()['rows']),1)

    @override_settings(CACHE_URL='rediss://example.invalid',
                       CACHES={'default':{'BACKEND':'django.core.cache.backends.locmem.LocMemCache',
                                          'LOCATION':'isolated-youtube'}})
    def test_shared_guide(self):
        cache.clear()
        with patch('news_app.services.youtube_service.writer') as writer:
            writer.return_value.__enter__.return_value = True
            self.assertTrue(self.update()['fresh'])
            self.assertFalse(self.update()['fresh'])
        self.assertEqual(self.http.call_count,14)
        self.assertEqual(yt.read_state()['requests'],14)
        self.assertFalse((self.directory / 'state.json').exists())
