import json
from unittest import mock
import urllib.error

from django.core.cache import cache
from django.test import TestCase

from apps.siteconfig.models import SiteSettings

from . import github

USER = {'public_repos': 12, 'followers': 7, 'html_url': 'https://github.com/octo'}
REPOS = [
    {'name': 'api-kit', 'html_url': 'https://github.com/octo/api-kit', 'description': 'A kit', 'stargazers_count': 5, 'language': 'Python', 'fork': False, 'pushed_at': '2026-12-01T10:00:00Z'},
    {'name': 'web', 'html_url': 'https://github.com/octo/web', 'description': None, 'stargazers_count': 2, 'language': 'Python', 'fork': False, 'pushed_at': '2026-11-01T10:00:00Z'},
    {'name': 'shell', 'html_url': 'https://github.com/octo/shell', 'description': 'x', 'stargazers_count': 1, 'language': 'Shell', 'fork': False, 'pushed_at': '2026-10-01T10:00:00Z'},
    {'name': 'forked', 'html_url': 'https://github.com/octo/forked', 'description': 'y', 'stargazers_count': 99, 'language': 'Go', 'fork': True, 'pushed_at': '2026-12-05T10:00:00Z'},
]


def fake_open(req, timeout=0):
    body = USER if req.full_url.endswith('/users/octo') else REPOS
    m = mock.MagicMock()
    m.__enter__.return_value.read.return_value = json.dumps(body).encode()
    return m


class GithubStatsTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_numbers_languages_and_forks_ignored(self):
        with mock.patch('urllib.request.urlopen', side_effect=fake_open):
            d = github.get_stats('octo')
        self.assertEqual((d['repos'], d['followers'], d['stars']), (12, 7, 8))
        self.assertEqual([(l['name'], l['pct']) for l in d['languages']], [('Python', 67), ('Shell', 33)])
        self.assertEqual([r['name'] for r in d['recent']], ['api-kit', 'web', 'shell'])

    def test_is_cached(self):
        with mock.patch('urllib.request.urlopen', side_effect=fake_open) as m:
            github.get_stats('octo')
            github.get_stats('octo')
        self.assertEqual(m.call_count, 2)  # two calls (user + repos) for the first lookup only

    def test_failure_is_silent_and_remembered(self):
        with mock.patch('urllib.request.urlopen', side_effect=urllib.error.URLError('down')) as m:
            self.assertIsNone(github.get_stats('octo'))
            self.assertIsNone(github.get_stats('octo'))
        self.assertEqual(m.call_count, 1)

    def test_bad_username_never_calls_github(self):
        with mock.patch('urllib.request.urlopen') as m:
            self.assertIsNone(github.get_stats('../etc'))
            self.assertIsNone(github.get_stats(''))
        m.assert_not_called()

    def test_home_shows_section_or_hides_it(self):
        s = SiteSettings.load()
        s.github = 'https://github.com/octo'
        s.save()
        self.assertEqual(s.github_username, 'octo')
        with mock.patch('urllib.request.urlopen', side_effect=fake_open):
            r = self.client.get('/')
        self.assertContains(r, 'Live from GitHub.')
        self.assertContains(r, 'api-kit')
        cache.clear()
        with mock.patch('urllib.request.urlopen', side_effect=urllib.error.URLError('down')):
            self.assertNotContains(self.client.get('/'), 'Live from GitHub.')
        s.show_github = False
        s.save()
        cache.clear()
        with mock.patch('urllib.request.urlopen', side_effect=fake_open):
            self.assertNotContains(self.client.get('/'), 'Live from GitHub.')
