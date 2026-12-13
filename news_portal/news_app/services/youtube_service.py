"""Allowlisted YouTube discovery. One writer per shared state directory."""
import json
import math
import re
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from django.core.cache import cache
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
from django.conf import settings
from django.core.files import locks
from .diagnostics import report

VIDEO = re.compile(r'[A-Za-z0-9_-]{11}')
CHANNEL = re.compile(r'UC[A-Za-z0-9_-]{22}')
PACIFIC = ZoneInfo('America/Los_Angeles')
LANGUAGES = ('English', 'Hindi', 'Marathi')


def channels():
    result = {}
    for line in settings.YOUTUBE_CHANNEL_FILE.read_text(encoding='utf-8-sig').splitlines():
        fields = [part.strip() for part in line.split('|')]
        if len(fields) == 3:
            cid, language, name = fields
            if CHANNEL.fullmatch(cid) and language in LANGUAGES and name:
                result[cid] = (language, name)
    return result


def manual(stream):
    """Rebuild only recognized embeds. Never pass stored HTML through to templates."""
    match = re.search(
        r"""(?:^|\ssrc\s*=\s*["'])https://(?:www\.)?youtube(?:-nocookie)?\.com/embed/"""
        r"""(?:([A-Za-z0-9_-]{11})|live_stream\?channel=(UC[A-Za-z0-9_-]{22}))(?=["'?&]|$)""",
        stream.embed_code.strip())
    if not match:
        return None
    video, cid = match.groups()
    row = dict(key=str(stream.pk), name=stream.title, title=stream.title, language='Manual')
    if video:
        return dict(row, video=video)
    return dict(row, channel=cid)


class Failure(Exception):
    pass


class Quota(Failure):
    pass


def api(resource, **params):
    response = None
    try:
        response = requests.get('https://www.googleapis.com/youtube/v3/' + resource,
                                headers={'X-Goog-Api-Key': settings.YOUTUBE_API_KEY},
                                params=params, timeout=(3, 5), allow_redirects=False)
        if response.status_code == 429 or response.status_code == 403 and any(
                reason in response.text for reason in ('quotaExceeded', 'dailyLimitExceeded', 'rateLimitExceeded')):
            report('youtube', 'quota', response.status_code)
            raise Quota
        response.raise_for_status()
        items = response.json().get('items')
        if not isinstance(items, list) or not all(isinstance(x, dict) for x in items):
            report('youtube', 'invalid_response', response.status_code)
            raise Failure
        return items
    except requests.Timeout:
        report('youtube', 'timeout')
        raise Failure from None
    except (requests.RequestException, ValueError, AttributeError):
        report('youtube', 'upstream_failure', getattr(response, 'status_code', None))
        raise Failure from None


def discover(cid):
    items = api('search', part='snippet', type='video', channelId=cid, eventType='live',
                videoEmbeddable='true', videoSyndicated='true', maxResults=3)
    ids = []
    for item in items:
        vid = item.get('id', {}).get('videoId')
        if (isinstance(vid, str) and VIDEO.fullmatch(vid)
                and item.get('snippet', {}).get('channelId') == cid):
            ids.append(vid)
    return ids


def verify(candidates, allowed):
    found = {}
    ids = list(candidates)
    for start in range(0, len(ids), 50):
        batch = ids[start:start + 50]
        for item in api('videos', part='snippet,status,liveStreamingDetails', id=','.join(batch)):
            vid = item.get('id')
            snippet = item.get('snippet', {})
            status = item.get('status', {})
            details = item.get('liveStreamingDetails', {})
            cid = snippet.get('channelId')
            if (vid not in batch or cid != candidates[vid] or cid in found
                    or snippet.get('liveBroadcastContent') != 'live'
                    or status.get('privacyStatus') != 'public' or status.get('embeddable') is not True
                    or not details.get('actualStartTime') or details.get('actualEndTime')):
                continue
            language, name = allowed[cid]
            images = snippet.get('thumbnails', {})
            thumbnail = next((images[k].get('url', '') for k in ('high','medium','default') if k in images), '')
            # Keep thumbnail hosts and video paths tied to the validated ID.
            if not re.fullmatch(r'https://i\.ytimg\.com/vi/' + re.escape(vid) + r'/[\w.-]+\.jpg', thumbnail):
                thumbnail = ''
            found[cid] = dict(key=vid, video=vid, channel=cid, name=name, language=language,
                              publisher=snippet.get('channelTitle', name), title=snippet.get('title') or name,
                              thumbnail=thumbnail, status='live')
    return [found[cid] for cid in allowed if cid in found]


@contextmanager
def writer():
    if settings.CACHE_URL:
        # Use the shared service across hosts, including during rolling deploys.
        from redis import Redis, RedisError
        try:
            with Redis.from_url(settings.CACHE_URL, socket_timeout=4, socket_connect_timeout=4) as client:
                lock = client.lock('dailyupdates:youtube:writer', timeout=120)
                acquired = lock.acquire(blocking=False)
                try:
                    yield acquired
                finally:
                    if acquired:
                        lock.release()
        except RedisError:
            raise OSError('Shared guide unavailable') from None
    else:
        folder = settings.YOUTUBE_STATE_DIR
        folder.mkdir(exist_ok=True)
        with (folder / 'writer.lock').open('a+b') as handle:
            yield locks.lock(handle, locks.LOCK_EX | locks.LOCK_NB)


def read_state():
    if settings.CACHE_URL:
        return cache.get('youtube:state', {})
    path = settings.YOUTUBE_STATE_DIR / 'state.json'
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding='utf8'))


def save(state):
    if settings.CACHE_URL:
        cache.set('youtube:state', state, 172800)
        return
    path = settings.YOUTUBE_STATE_DIR / 'pending.json'
    path.write_text(json.dumps(state), encoding='utf8')
    path.replace(path.with_name('state.json'))


def schedule(count):
    # Reserve room for verification even under a small combined request limit.
    budget = max(0, settings.YOUTUBE_DAILY_REQUESTS)
    searches = min(settings.YOUTUBE_DAILY_SEARCHES, budget // 2)
    rounds = searches // count
    if rounds < 1:
        return None
    batches = math.ceil(count * 3 / 50)
    return math.ceil(86400 / rounds), max(90, math.ceil(86400 * batches / (budget - rounds * count)))


def refresh(state, allowed, now):
    day = datetime.fromtimestamp(now, PACIFIC).date().isoformat()
    if state.get('day') != day:
        state.update(day=day, requests=0, searches=0, exhausted=False)
    if state.get('exhausted'):
        raise Quota
    if now < state.get('retry', 0):
        raise Failure
    plan = schedule(len(allowed))
    if not plan:
        raise Quota
    discovery_interval, check_interval = plan
    if state.get('config') != list(allowed) or now >= state.get('discovered', 0) + discovery_interval:
        cost = len(allowed)
        if (state['searches'] + cost > settings.YOUTUBE_DAILY_SEARCHES
                or state['requests'] + cost + 1 > settings.YOUTUBE_DAILY_REQUESTS):
            if not state.get('candidates'):
                raise Quota
        else:
            state['requests'] += cost
            state['searches'] += cost
            save(state)
            results = {}
            failures = 0
            with ThreadPoolExecutor(max_workers=4) as pool:
                for start in range(0, cost, 4):
                    group = list(allowed)[start:start+4]
                    jobs = {cid: pool.submit(discover, cid) for cid in group}
                    for cid, job in jobs.items():
                        try:
                            results[cid] = job.result()
                        except Quota:
                            raise
                        except Failure:
                            failures += 1
                            results[cid] = [v for v, c in state.get('candidates', {}).items() if c == cid]
                    if failures == len(results):
                        raise Failure
            state.update(candidates={v: cid for cid, ids in results.items() for v in ids},
                         discovered=now, config=list(allowed), next_check=0, partial=bool(failures))
    if now < state.get('next_check', 0):
        return False
    candidates = {vid: cid for vid, cid in state.get('candidates', {}).items()
                  if cid in allowed and VIDEO.fullmatch(vid)}
    if not candidates:
        # An empty discovery is evidence only for the time of that search.
        state.update(rows=[], checked=state.get('discovered', 0),
                     next_check=state.get('discovered', now) + discovery_interval)
        return False
    cost = math.ceil(len(candidates) / 50)
    if state['requests'] + cost > settings.YOUTUBE_DAILY_REQUESTS:
        raise Quota
    state['requests'] += cost
    save(state)
    rows = verify(candidates, allowed)
    state.update(rows=rows, checked=now, next_check=now+check_interval, retry=0)
    return True


def listing(update=False, manual_request=False):
    now = int(time.time())
    message = ''
    fresh = False
    try:
        allowed = channels()
        state = read_state()
        if not settings.YOUTUBE_API_KEY or not allowed:
            report('youtube', 'missing_config')
            message = 'Automatic discovery is unavailable.'
        elif update:
            with writer() as acquired:
                if not acquired:
                    message = 'Another viewer is refreshing the guide. Check again shortly.'
                else:
                    state = read_state()
                    if manual_request and now < state.get('manual', 0) + 60:
                        message = 'Refresh is limited to once per minute.'
                    else:
                        if manual_request:
                            state['manual'] = now
                        try:
                            fresh = refresh(state, allowed, now)
                        except Quota:
                            state['exhausted'] = True
                            message = 'Daily YouTube allowance reached. Showing saved listings.'
                        except (Failure, TypeError, AttributeError, KeyError, ValueError):
                            if now >= state.get('retry', 0):
                                state['retry'] = now + 300
                            message = 'YouTube is temporarily unavailable. Showing saved listings.'
                        save(state)
        checked = state.get('checked', 0)
        rows = [r for r in state.get('rows', []) if r['channel'] in allowed
                and VIDEO.fullmatch(r['video']) and now - checked < 86400]
        if state.get('partial') and not message:
            message = 'Some channels could not be checked.'
        if not fresh:
            rows = [dict(row, status='previous') for row in rows]
        return dict(rows=rows, checked=checked, fresh=fresh, notice=message,
                    next_check=state.get('next_check', 0))
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        report('youtube', 'state_unavailable')
        return dict(rows=[], checked=0, fresh=False, notice='The channel guide is unavailable.')
