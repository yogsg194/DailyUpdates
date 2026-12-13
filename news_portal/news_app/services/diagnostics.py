"""Only fixed labels and validated HTTP status codes enter this logger."""
import logging

logger = logging.getLogger('dailyupdates.integrations')


def report(provider, event, status=None):
    if provider not in ('rss', 'newsapi', 'weather', 'youtube', 'gemini'):
        return
    if event not in ('missing_config', 'timeout', 'upstream_failure', 'no_articles',
                     'quota', 'invalid_response', 'state_unavailable', 'production_disabled'):
        return
    code = status if type(status) is int and 100 <= status <= 599 else '-'
    logger.warning('integration=%s event=%s http=%s', provider, event, code)
