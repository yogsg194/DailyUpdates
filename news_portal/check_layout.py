"""Optional manual QA. Requires Playwright and local Edge, outside deployment dependencies."""
import os
from unittest.mock import patch
from urllib.parse import urlsplit

import django
from playwright.sync_api import sync_playwright

os.environ.update(DJANGO_SETTINGS_MODULE='news_portal.settings', DEBUG='true',
                  RENDER='', RENDER_EXTERNAL_HOSTNAME='', CACHE_URL='', NEWS_PROVIDER='rss',
                  YOUTUBE_API_KEY='', GEMINI_API_KEY='', WEATHER_API_KEY='')
django.setup()
from django.conf import settings
from django.core.management import call_command
from django.contrib.staticfiles import finders
from django.test import Client
from news_app.services import rss
from news_app.services.publishers import DIFF_WORLD
from news_app.test_rss import item, xml


def sample(url):
    titles = ['Local preview of the international edition', 'Sample headline for the India edition',
              'An example of a longer editorial headline for layout testing',
              'Technology and society', 'Community reporting']
    tags = ['World', 'India', 'Science', 'Technology', 'Music']
    articles = []
    for i, title in enumerate(titles):
        if (i == 4) != (url == DIFF_WORLD):
            continue
        entry = item('test-' + str(i), title).replace('<item>', f'<item><category>{tags[i]}</category>')
        if url == DIFF_WORLD:
            entry = entry.replace('globalvoices.org', 'diff.wikimedia.org')
        articles.append(entry.replace('excerpt', 'excerpt for layout testing'))
    return rss.parse(xml(''.join(articles)), url)


def render():
    db = settings.DATABASES['default']
    assert settings.DEBUG and db['ENGINE'].endswith('sqlite3')
    db['NAME'] = ':memory:'
    call_command('migrate', verbosity=0)
    settings.ALLOWED_HOSTS = ['localhost']
    client = Client(HTTP_HOST='localhost')
    with patch.object(rss, 'download', side_effect=sample), patch('news_app.views.guide', return_value=dict(rows=[], checked=0, fresh=False, notice='')):
        return {url: client.get(url).content for url in ['/', '/category/science/', '/?q=India']}


def check_grid(page, width):
    # Measure resting positions outside the button's deliberate 2px hover lift.
    page.mouse.move(0, 0)
    grid = page.locator('.news-grid')
    grid.locator('article').first.scroll_into_view_if_needed()
    page.locator('.launch').wait_for(state='hidden')
    columns = grid.evaluate("g=>getComputedStyle(g).gridTemplateColumns.split(' ').length")
    assert columns == (3 if width >= 1024 else 2 if width >= 680 else 1)
    cards = grid.locator('.story').evaluate_all("""cards=>cards.map(card=>{
        const box=card.getBoundingClientRect();
        const read=card.querySelector('.primary').getBoundingClientRect();
        const date=card.querySelector('.story-date').getBoundingClientRect();
        return [box.width,box.height,read.top-box.top,read.height,date.top-box.top];
    })""")
    assert cards and all(max(values) - min(values) < 0.05 for values in zip(*cards)), cards


def main():
    pages = render()

    def serve(route):
        url = urlsplit(route.request.url)
        if url.hostname != 'localhost':
            return route.abort()
        if url.path.startswith('/static/'):
            file = finders.find(url.path[8:])
            if file:
                return route.fulfill(path=file)
        key = url.path + ('?' + url.query if url.query else '')
        if key in pages:
            return route.fulfill(content_type='text/html; charset=utf-8', body=pages[key])
        route.abort()

    with sync_playwright() as p:
        browser = p.chromium.launch(channel='msedge', headless=True)
        for width, height, theme in [(1440, 1100, 'light'), (390, 844, 'dark'),
                                     (360, 800, 'light'), (768, 1024, 'dark'), (1024, 900, 'dark')]:
            page = browser.new_page(viewport={'width': width, 'height': height},
                                    color_scheme=theme, reduced_motion='reduce')
            page.route('**/*', serve)
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            for path in pages:
                page.goto('http://localhost' + path)
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                assert not page.locator('.news-art, .story figure, .photo-credit').count()
                assert page.locator('.story.text-only').count()
                if path == '/':
                    assert page.locator('.hero:visible').count() == 1
                    assert page.locator('.rank.text-only').count() == 5
                    page.locator('[data-step="1"]').click()
                    assert page.locator('#position').inner_text().startswith('2')
                    page.locator('.hero:visible').evaluate('''card=>{
                        card.classList.remove('text-only');
                        card.insertAdjacentHTML('afterbegin','<figure><img class="news-art" src="/missing.jpg"></figure><small class="photo-credit"></small>');
                    }''')
                    page.wait_for_selector('.hero.text-only:visible')
                    assert not page.locator('.hero:visible figure, .hero:visible .photo-credit').count()
                check_grid(page, width)
                initial = page.locator('html').get_attribute('data-theme')
                page.locator('#theme').click()
                assert page.locator('html').get_attribute('data-theme') != initial
                check_grid(page, width)
            assert not errors, errors
            print(width, 'passed')
            page.close()
        browser.close()


if __name__ == '__main__':
    main()
