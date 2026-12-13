"""Reviewed text permissions. Images and AI require separate, explicit opt-in."""
import re
from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Publisher:
    name: str
    website: str
    feeds: dict
    license: str
    license_url: str
    guidelines: str
    attribution: str = 'Author, publisher, original link, license and excerpt label'
    excerpts: bool = True
    images: bool = False
    ai: bool = False
    enabled: bool = True


BASE = 'https://globalvoices.org/'
WORLD = BASE + 'feed/'
INDIA = BASE + '-/world/south-asia/india/feed/'
DIFF = 'https://diff.wikimedia.org/'
DIFF_WORLD = DIFF + 'feed/'
DIFF_INDIA = DIFF + 'tag/india/feed/'
TOPICS = {
    'technology': 'technology', 'business': 'economics-business',
    'sports': 'sport', 'entertainment': 'film', 'science': 'science',
    'health': 'health', 'politics': 'politics',
}
GV_FEEDS = {BASE + '-/topics/' + slug + '/feed/': (topic,) for topic, slug in TOPICS.items()}
GV_FEEDS.update({
    BASE + '-/topics/music/feed/': ('entertainment',),
    WORLD: ('', 'general', 'international'),
    INDIA: ('', 'general', 'india'),
})
PUBLISHERS = (
    Publisher('Global Voices', BASE, GV_FEEDS, 'CC BY 3.0',
              'https://creativecommons.org/licenses/by/3.0/',
              BASE + 'about/global-voices-attribution-policy/', images=True, ai=True),
    Publisher('Wikimedia Diff', DIFF, {DIFF_WORLD: ('', 'general', 'international'),
                                       DIFF_INDIA: ('india',)}, 'CC BY-SA 4.0',
              'https://creativecommons.org/licenses/by-sa/4.0/',
              DIFF + 'editorial-guidelines/',
              'Credit author, publisher, original and license. Share excerpts under CC BY-SA 4.0.', images=True),
)
ALLOWED = {url: p for p in PUBLISHERS if p.enabled for url in p.feeds}
FEEDS = {topic: tuple(url for url, p in ALLOWED.items() if topic in p.feeds[url])
         for topic in ('', 'general', 'india', 'international', *TOPICS)}


def source(article):
    origin = urlsplit(article['url'])
    return next((p for p in PUBLISHERS if p.enabled and
                 p.website == f'{origin.scheme}://{origin.netloc}/'), None)


# Defense in depth alongside the system instruction and a tool-free model.
INSTRUCTIONS = re.compile(
    r'(ignore|disregard|override|forget).{0,60}(instructions?|prompts?|rules?|previous)|'
    r'(system|developer)\s*(:|prompt|message)|reveal.{0,30}(secret|key|prompt)|'
    r'<\|.*?\|>|follow these instructions', re.I)


def eligible(article):
    publisher = source(article)
    text = ' '.join(article[k] for k in ('title', 'description', 'publisher'))
    return bool(publisher and publisher.ai and len(article['description'].split()) >= 3
                and not INSTRUCTIONS.search(text))
