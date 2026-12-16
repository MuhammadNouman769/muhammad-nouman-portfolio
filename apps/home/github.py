"""Public GitHub numbers for the home page. Cached, and silent when GitHub is unreachable."""
import json
import urllib.error
import urllib.request

from django.core.cache import cache

API = 'https://api.github.com'
TTL_OK, TTL_FAIL = 6 * 3600, 15 * 60


def _get(path):
    req = urllib.request.Request(API + path, headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'portfolio-site'})
    with urllib.request.urlopen(req, timeout=4) as resp:
        return json.loads(resp.read().decode('utf-8'))


def get_stats(username):
    """Dict of profile numbers and latest repos, or None."""
    if not username or not username.replace('-', '').isalnum():
        return None
    key = f'github:{username.lower()}'
    hit = cache.get(key)
    if hit is not None:
        return hit or None
    try:
        user = _get(f'/users/{username}')
        repos = _get(f'/users/{username}/repos?per_page=100&sort=pushed')
    except (urllib.error.URLError, OSError, ValueError, TimeoutError):
        cache.set(key, False, TTL_FAIL)
        return None
    own = [r for r in repos if not r.get('fork')]
    langs = {}
    for r in own:
        if r.get('language'):
            langs[r['language']] = langs.get(r['language'], 0) + 1
    data = {
        'username': username, 'url': user.get('html_url') or f'https://github.com/{username}',
        'repos': user.get('public_repos', len(own)), 'followers': user.get('followers', 0),
        'stars': sum(r.get('stargazers_count', 0) for r in own),
        'languages': [{'name': k, 'count': v, 'pct': round(100 * v / sum(langs.values()))} for k, v in sorted(langs.items(), key=lambda kv: -kv[1])[:5]],
        'recent': [{'name': r['name'], 'url': r['html_url'], 'text': (r.get('description') or '')[:90], 'stars': r.get('stargazers_count', 0),
                    'language': r.get('language') or '', 'pushed': (r.get('pushed_at') or '')[:10]} for r in own[:4]],
    }
    cache.set(key, data, TTL_OK)
    return data
