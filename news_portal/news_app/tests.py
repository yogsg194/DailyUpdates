import tempfile
from io import BytesIO
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from unittest.mock import patch
import requests
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from .models import BlogPost, LiveStream
from .services.news import news, CATEGORIES

ROW = dict(url='https://globalvoices.org/2026/01/01/story/',title='Science report',source={'name':'Wire'},
           publishedAt='2026-01-01T12:00:00Z',description='A laboratory report.')
DATA = dict(articles=[ROW],location=dict(localtime='2026-01-01 12:00',name='Mumbai'),
            current=dict(condition=dict(text='Rain'),temp_c=22,humidity=55,feelslike_c=24),
            forecast=dict(forecastday=[{'date':'2026-01-01'}]))


@override_settings(YOUTUBE_API_KEY='',NEWS_PROVIDER='rss',NEWS_API_KEY=None,WEATHER_API_KEY='test',GEMINI_API_KEY='test',
                   GEMINI_MODEL='test',AI_SESSION=10,AI_IP=20,AI_DAILY=30,
                   CACHES={'default':{'BACKEND':'django.core.cache.backends.locmem.LocMemCache'}})
class Portal(TestCase):
    def setUp(self):
        state = patch('news_app.services.youtube_service.read_state', return_value={})
        state.start()
        self.addCleanup(state.stop)
        cache.clear()
        http = patch('news_app.services.news.requests.get')
        self.http = http.start()
        self.enterContext(patch('news_app.services.photos.open_graph', return_value=None))
        self.http.return_value.json.return_value = DATA
        response = self.http.return_value.__enter__.return_value
        response.status_code = 200
        response.headers = {'Content-Type': 'application/rss+xml'}
        response.iter_content.return_value = [b'''<rss xmlns:dc="http://purl.org/dc/elements/1.1/">
            <channel><item><title>Science report</title><dc:creator>Reporter</dc:creator>
            <link>https://globalvoices.org/2026/01/01/story/</link>
            <pubDate>Thu, 01 Jan 2026 12:00:00 GMT</pubDate>
            <description>A laboratory report.</description></item></channel></rss>''']
        ai = patch('news_app.services.ai.generate',return_value='Summary')
        self.generate = ai.start()
        self.addCleanup(http.stop)
        self.addCleanup(ai.stop)

    def post(self, path='chat', **data):
        return self.client.post('/api/ai/'+path+'/',data,content_type='application/json')

    def test_home(self):
        page = self.client.get('/')
        self.assertTrue(page.context['configured'])
        self.assertContains(page, 'CC BY 3.0')
        self.assertContains(page, 'Science report')
        self.assertNotContains(self.client.get('/?q=other'),'Science report')
        self.assertEqual(self.http.call_count, 3)
        self.generate.assert_not_called()

    def test_categories(self):
        for topic in CATEGORIES:
            self.assertContains(self.client.get('/category/'+topic+'/'),'Science report')
        self.assertEqual(self.client.get('/category/bad/').status_code,404)
        self.assertContains(self.client.get('/stories'),'Top stories')

    def test_weather(self):
        self.assertContains(self.client.get('/weather'),'Mumbai')
        self.assertContains(self.client.get('/weather'),'Rain')
        self.http.assert_called_once()

    def test_auth(self):
        for url in ['/login','/signup']:
            self.assertContains(self.client.get(url),'Continue with Google')
        fields = dict(email='reader@example.org',password='test-example')
        self.client.post('/signup',dict(fields,name='Reader'))
        self.client.post('/login',fields)
        page = self.client.get('/')
        self.assertContains(page,'Reader')
        self.assertContains(page,'Create Blog')
        self.assertEqual(self.client.get('/blog').status_code,200)
        self.assertEqual(self.client.get('/logout/').status_code,405)
        self.client.post('/logout/')
        self.assertNotIn('user_name',self.client.session)

    def test_google_state(self):
        self.client.force_login(get_user_model().objects.create_user(username='tester',first_name='Taylor'))
        self.assertContains(self.client.get('/'),'Taylor')
        self.assertContains(self.client.get('/'),'Create Blog')
        self.client.post('/logout/')
        self.assertNotContains(self.client.get('/'),'Create Blog')

    def test_blog(self):
        self.assertRedirects(self.client.post('/blog'),'/login')
        session=self.client.session
        session.update(dict(user_name='invalid',user_email='bad@example.org'))
        session.save()
        self.assertRedirects(self.client.get('/blog'),'/login')
        blog=BlogPost.objects.create(title='Story',content='<script>bad()</script>',image='x.png')
        self.assertContains(self.client.get('/blog/Story/'),'&lt;script&gt;')
        self.client.post(f'/post/{blog.pk}/',dict(name='Pat',email='a@example.org',message='Thanks'))
        self.assertEqual(blog.comments.count(),1)

    def test_stream(self):
        LiveStream.objects.create(title='Bad',embed_code='<iframe src="https://example.com"></iframe>')
        LiveStream.objects.create(title='Good',embed_code='<iframe src="https://www.youtube.com/embed/abcdefghijk"></iframe>')
        self.assertContains(self.client.get('/live/'),'abcdefghijk')
        self.assertNotContains(self.client.get('/live/'),'example.com')

    def test_chat(self):
        self.assertEqual(self.post(message='Science').json()['sources'][0]['url'],ROW['url'])
        self.post(message='Explain',language='Hinglish')
        self.assertTrue(self.generate.call_args.args[0]['history'])

    @override_settings(NEWS_PROVIDER='newsapi', NEWSAPI_ENABLED=True, NEWS_API_KEY='test')
    def test_development_preview_excluded_from_ai(self):
        ref = news()[0]['id']
        self.assertEqual(self.post('summarize', id=ref).status_code, 503)
        self.assertEqual(self.post(message='Science').status_code, 503)
        self.assertEqual(self.post('briefing/refresh').status_code, 503)
        self.generate.assert_not_called()

    def test_summary(self):
        ref=news()[0]['id']
        for _ in range(2):
            self.assertEqual(self.post('summarize',id=ref).json()['answer'],'Summary')
        self.generate.assert_called_once()
        self.assertEqual(self.post('summarize',id='f'*64).status_code,404)

    def test_brief(self):
        self.assertEqual(self.post('briefing/refresh',language='Hindi').status_code,200)
        self.assertEqual(self.client.get('/api/ai/briefing/?language=Hindi').status_code,200)
        self.generate.assert_called_once()

    def test_invalid(self):
        for m in ['','x'*501,42,'name@example.org']:
            self.assertEqual(self.post(message=m).status_code,400)
        self.assertEqual(self.post('summarize',id='https://example.org').status_code,400)
        self.assertEqual(Client(enforce_csrf_checks=True).post('/logout/').status_code,403)
        self.assertEqual(Client(enforce_csrf_checks=True).post('/api/ai/chat/').status_code,403)
        self.generate.assert_not_called()

    @override_settings(NEWS_PROVIDER='newsapi',GEMINI_API_KEY='',NEWS_API_KEY='',WEATHER_API_KEY='')
    def test_missing(self):
        self.assertEqual(self.post(message='hello').status_code,503)
        self.assertContains(self.client.get('/'),'No headlines')
        self.assertContains(self.client.get('/weather'),'unavailable')
        self.http.assert_not_called()

    def test_timeout(self):
        self.generate.side_effect=TimeoutError()
        self.assertEqual(self.post(message='hello').status_code,504)

    def test_outage(self):
        self.http.side_effect=requests.Timeout()
        self.assertContains(self.client.get('/'),'No headlines')
        self.assertContains(self.client.get('/weather'),'unavailable')
        self.assertEqual(self.post(message='hello').status_code,503)

    def test_quota(self):
        failure=Exception()
        failure.code=429
        self.generate.side_effect=failure
        for _ in range(2):
            self.assertEqual(self.post(message='hello').status_code,429)
        self.generate.assert_called_once()

    @override_settings(AI_SESSION=1)
    def test_limit(self):
        self.post(message='hello')
        self.assertEqual(self.post(message='hello').status_code,429)

    @override_settings(AI_DAILY=0)
    def test_daily(self):
        self.assertEqual(self.post(message='hello').status_code,429)
        self.generate.assert_not_called()

    def test_upload(self):
        self.client.force_login(get_user_model().objects.create_user(username='writer'))
        fields=dict(title='A/B',content='A short story')
        invalid=SimpleUploadedFile('cover.jpg',b'invalid')
        self.client.post('/blog',dict(fields,image=invalid))
        self.assertFalse(BlogPost.objects.exists())
        with tempfile.TemporaryDirectory() as root, override_settings(MEDIA_ROOT=root):
            buf=BytesIO()
            Image.new('RGB',(16,16)).save(buf,'PNG')
            image=SimpleUploadedFile('cover.png',buf.getvalue())
            response=self.client.post('/blog',dict(fields,image=image))
            self.assertRedirects(response,f'/post/{BlogPost.objects.get().pk}/')

    @override_settings(AI_IP=1)
    def test_ip_limit_across_sessions(self):
        self.post(message='news')
        self.client=Client()
        self.assertEqual(self.post(message='sports').status_code,429)

    @override_settings(NEWS_PROVIDER='newsapi', NEWSAPI_ENABLED=True, NEWS_API_KEY='test')
    def test_unsafe_sources(self):
        self.http.return_value.json.return_value={'articles':[dict(ROW,url='javascript:alert(1)'), None]}
        self.assertEqual(news(),[])

    def test_busy(self):
        self.client.get('/')
        cache.set('lock:'+self.client.session['ai_identity'],1)
        self.assertEqual(self.post(message='news').status_code,409)
        self.generate.assert_not_called()

    def test_health(self):
        with self.assertNumQueries(0):
            self.assertEqual(self.client.get('/healthz/').content,b'ok')
        self.http.assert_not_called()

    def test_custom_signup_validation_and_throttle(self):
        page = self.client.post('/signup',dict(name='Test',email='test@example.org',password='123456789'))
        self.assertTrue(page.context['form'].errors.get('password'))
        for _ in range(19):
            self.client.post('/login',{})
        self.assertEqual(self.client.post('/login',{}).status_code,429)

    def test_import_safety(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError
        from django.core import serializers
        from pathlib import Path
        from io import StringIO

        blog = BlogPost.objects.create(title='Fixture', content='Post', image='blog_images/cover.png')
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'export.json'
            source.write_text(serializers.serialize('json', [blog]), encoding='utf8')
            with self.assertNumQueries(0):
                call_command('import_content',str(source),stdout=StringIO())
            with self.assertRaises(CommandError):
                call_command('import_content',str(source),apply=True)
            source.write_text('[{"model":"auth.user"}]', encoding='utf8')
            with self.assertRaises(CommandError):
                call_command('import_content',str(source))
