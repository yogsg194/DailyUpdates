import secrets
from datetime import datetime, timedelta
from django import forms
from django.core.cache import cache
from django.contrib.auth.password_validation import validate_password
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.hashers import make_password
from django.http import Http404, HttpResponse, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from .services import youtube_service as youtube
from django.middleware.csrf import rotate_token
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import BlogPost, Comment, LiveStream, User
from .services.publishers import source, eligible
from .services.news import CATEGORIES, digest, forecast, news


def health(request):
    return HttpResponse('ok', content_type='text/plain')


def layout(request):
    if 'ai_identity' not in request.session:
        request.session['ai_identity'] = secrets.token_hex(16)
    user = request.user
    name = email = ''
    if user.is_authenticated:
        name, email = user.get_full_name() or user.get_username(), user.email
    elif request.session.get('user_email') and request.session.get('user_name'):
        account = User.objects.filter(email=request.session['user_email'],
                                      name=request.session['user_name']).first()
        if account:
            name, email = account.name, account.email
    return dict(rss_news=settings.NEWS_PROVIDER == "rss", reader=name, address=email, categories=CATEGORIES, max_input=settings.AI_INPUT,
                navigation=[('/', 'Home'), ('/stories', 'Topics'), ('/weather', 'Weather'), ('/live/', 'Live')])


def cards(category=''):
    # Presentation metadata stays out of the eight-field cached records.
    return [dict(a, credit=source(a), can_summarize=eligible(a))
            if settings.NEWS_PROVIDER == 'rss' else a for a in news(category, credits=True)]


def highlights(articles):
    # Compare against the latest report in this edition, including filtered editions.
    # Avoid placing an old photograph ahead of current news during quiet periods.
    if not articles:
        return []
    cutoff = (datetime.fromisoformat(articles[0]['date']) - timedelta(days=3)).isoformat(' ', 'minutes')
    return sorted(articles, key=lambda a: not (a.get('photo') and a['date'] >= cutoff))


def featured(articles):
    first, rest, seen = [], [], set()
    for article in articles:
        publisher = article.get('credit')
        name = publisher.name if publisher else article['publisher']
        (rest if name in seen else first).append(article)
        seen.add(name)
    return (first + rest)[:5]


def home(request):
    query = request.GET.get('q', '').strip()[:100]
    items = cards()
    publishers = sorted({a['credit'].name for a in items if a.get('credit')})
    selected = request.GET.get('publisher', '')
    if selected not in publishers:
        selected = ''
    items = [a for a in items if (not selected or a['credit'].name == selected)
             and query.casefold() in (a['title'] + ' ' + a['description']).casefold()]
    ranked = highlights(items) if settings.NEWS_PROVIDER == 'rss' else items
    return render(request, 'home.html', dict(
        guide=guide(), query=query, articles=items, heroes=ranked[:4], featured=featured(ranked),
        publishers=publishers, selected=selected,
        configured=settings.NEWS_PROVIDER == 'rss' or bool(settings.NEWS_API_KEY),
        blogs=BlogPost.objects.order_by('-created_at')[:8]))


def stories(request):
    return render(request, 'stories.html', dict(articles=cards(), heading='Topics'))


def category_news(request, category):
    if category not in CATEGORIES:
        raise Http404
    return render(request, 'Categories.html', dict(heading=category, articles=cards(category)))


class Login(forms.Form):
    email = forms.EmailField()
    password = forms.CharField(strip=False, widget=forms.PasswordInput, max_length=1024)


class Signup(Login):
    name = forms.CharField(max_length=100)
    field_order = ['name', 'email', 'password']
    password = forms.CharField(min_length=8, strip=False, widget=forms.PasswordInput, max_length=128)

    def clean_password(self):
        password = self.cleaned_data['password']
        validate_password(password)
        return password


@sensitive_post_parameters('password')
def login(request, register=False):
    if request.method == 'POST':
        key = 'auth:' + digest(request.META.get('REMOTE_ADDR', ''))
        cache.add(key, 0, 60)
        if cache.incr(key) > 20:
            return HttpResponse('Too many attempts. Please wait a minute.', status=429)
    form = (Signup if register else Login)(request.POST if request.method == 'POST' else None)
    if form.is_valid():
        values = form.cleaned_data
        account = User.objects.filter(email=values['email']).first()
        if register:
            _, created = User.objects.get_or_create(
                email=values['email'], defaults={'name': values['name'],
                                                  'password': make_password(values['password'])})
            if created:
                messages.success(request, 'Account created. Please sign in.')
                return redirect('login')
            form.add_error('email', 'Email already registered.')
        elif account and account.check_password(values['password']):
            request.session.flush()
            rotate_token(request)
            request.session.update(dict(user_name=account.name, user_email=account.email))
            return redirect('home')
        else:
            form.add_error(None, 'Invalid email or password.')
    return render(request, 'signup.html' if register else 'login.html',
                  dict(form=form, register=register, heading='Create account' if register else 'Login'))


@sensitive_post_parameters('password')
def signup(request):
    return login(request, True)


@require_POST
def logout(request):
    auth_logout(request)
    return redirect('home')


class PostForm(forms.ModelForm):
    class Meta:
        model = BlogPost
        fields = ('title', 'content', 'image')

    def clean_image(self):
        photo = self.cleaned_data['image']
        if not hasattr(photo, 'image'):
            return photo
        pic = photo.image
        if photo.size > 5242880 or pic.width * pic.height > 20000000 or pic.format not in ('JPEG','PNG','WEBP'):
            raise forms.ValidationError('Choose JPEG, PNG or WebP up to 5 MB and 20 megapixels.')
        photo.name = 'cover.' + pic.format.lower()
        return photo


CommentForm = forms.modelform_factory(Comment, fields=['name', 'email', 'message'])


def blog(request):
    if not layout(request)['reader']:
        messages.error(request, 'Please sign in to publish.')
        return redirect('login')
    form = PostForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        try:
            post = form.save()
        except OSError:
            form.add_error('image', 'Upload unavailable. Please select the image and try again.')
            return render(request, 'blog.html', dict(form=form, heading='Create Blog'), status=503)
        messages.success(request, 'Blog published.')
        return redirect('post', pk=post.pk)
    return render(request, 'blog.html', dict(form=form, heading='Create Blog'))


def blog_detail(request, title=None, pk=None):
    blog = get_object_or_404(BlogPost, pk=pk) if pk else BlogPost.objects.filter(title=title).first()
    if not blog:
        raise Http404
    form = CommentForm(request.POST or None)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.blog = blog
        comment.save()
        return redirect('post', pk=blog.pk)
    return render(request, 'blog_detail.html', dict(blog=blog, form=form, heading=blog.title,
                                                    minutes=max(1,(len(blog.content.split())+199)//200)))


def guide(update=False, manual=False):
    data = youtube.listing(update, manual)
    if not data['rows']:
        data['rows'] = [item for stream in LiveStream.objects.order_by('-created_at')
                        if (item := youtube.manual(stream))]
        data['fresh'] = False
    return data


@never_cache
def live_stream(request):
    data = guide()
    selected = next((row for row in data['rows'] if row['key'] == request.GET.get('channel')), None)
    return render(request, 'live.html', dict(guide=data, heading='Live news',
                  selected=selected or next(iter(data['rows']), None)))


@never_cache
@require_POST
def live_update(request):
    return JsonResponse(guide(True, request.POST.get('manual') == '1'))


def weather(request):
    data = forecast(request.GET.get('city', request.GET.get('location','Mumbai')).strip())
    try:
        local = data['location']['localtime']
        hour = int(local.split()[1].split(':')[0])
        current = data['current']
        condition = current['condition']['text'].lower()
        days = data['forecast']['forecastday']
        astro = days[0].get('astro', {})
        hours = [h for day in days for h in day.get('hour',[]) if h['time'][:13]>=local[:13]][:12]
        sky = next((k for k in ['thunder','snow','rain','drizzle','fog','mist','cloud','overcast']
                    if k in condition), 'sun' if current.get('is_day') else 'night')
        stats = [('Feels like °C',current.get('feelslike_c')), ('Wind km/h',current.get('wind_kph')),
                 ('Humidity %',current.get('humidity')), ('Visibility km',current.get('vis_km')),
                 ('UV',current.get('uv')), ('Sunrise',astro.get('sunrise')), ('Sunset',astro.get('sunset'))]
        greeting = 'morning' if 5<=hour<12 else 'afternoon' if 12<=hour<17 else 'evening' if 17<=hour<21 else 'night'
        return render(request,'Weather.html',dict(w=data,days=days,hours=hours,sky=sky,stats=stats,greeting=greeting))
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        return render(request,'Weather.html')
