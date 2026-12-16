from django.core.cache import cache

from apps.analytics.utils import client_ip


def too_many(request, kind, limit, window):
    """True once this visitor has made more than `limit` calls of `kind` in `window` seconds."""
    key = f'rl:{kind}:{client_ip(request) or "unknown"}'
    cache.add(key, 0, window)
    try:
        return cache.incr(key) > limit
    except ValueError:
        return False
