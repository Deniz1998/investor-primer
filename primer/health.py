"""Source cadence policies: static documents do not expire merely by staying unchanged."""
from datetime import datetime, timezone
from urllib.parse import urlsplit


def source_health(source, at=None):
    at = at or datetime.now(timezone.utc)
    path = urlsplit(source['url']).path.lower().rstrip('/')
    # Only feeds, indexes and explicit latest-news endpoints have a publishing cadence.
    dynamic = path.endswith(('/feed', '/rss', '/news', '/blog', '/latest', '/newsroom'))
    if source.get('disabled'):
        return {'state': 'disabled', 'replace': True, 'reason': 'Explicitly disabled; historical evidence retained.'}
    if source.get('failures', 0) >= 2:
        return {'state': 'broken', 'replace': True, 'reason': 'Repeated retrieval failures.'}
    if source.get('failures', 0):
        return {'state': 'retry', 'replace': True, 'reason': 'Retrieval failed; discover alternatives while retrying.'}
    changed = source.get('changed_at')
    if dynamic and changed and (at - datetime.fromisoformat(changed)).days >= 30:
        return {'state': 'quiet', 'replace': True, 'reason': 'Dynamic feed/index unchanged for 30 days; seek fresher coverage.'}
    return {'state': 'active' if source.get('checked_at') else 'unverified', 'replace': False,
            'reason': 'Static historical documents remain useful; dynamic pages have a 30-day quiet threshold.'}