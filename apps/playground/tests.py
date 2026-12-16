import json

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from apps.blog.models import Post
from apps.books.models import Book
from apps.estimator.models import EstimateOption
from apps.projects.models import Project


class ApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.p = Project.objects.create(title='Alpha Platform', summary='Sum.', status='live', order=1)
        Project.objects.create(title='Draft Thing', summary='x', published=False, order=2)
        Book.objects.create(title='Open Book', summary='s', download_price=200)
        Book.objects.create(title='Hidden Book', summary='s', published=False)

    def get(self, path):
        r = self.client.get(path)
        return r, json.loads(r.content)

    def test_index_and_health(self):
        r, d = self.get('/api/v1/')
        self.assertEqual(r.status_code, 200)
        self.assertIn('GET /api/v1/projects/', d['endpoints'])
        self.assertEqual(self.get('/api/v1/health/')[1]['status'], 'ok')

    def test_projects_only_published_with_filters(self):
        _, d = self.get('/api/v1/projects/')
        self.assertEqual([p['title'] for p in d['results']], ['Alpha Platform'])
        self.assertEqual(self.get('/api/v1/projects/?q=zzz')[1]['count'], 0)
        self.assertEqual(self.get('/api/v1/projects/?status=live')[1]['count'], 1)
        r, d = self.get(f'/api/v1/projects/{self.p.slug}/')
        self.assertEqual(d['slug'], self.p.slug)
        self.assertEqual(self.get('/api/v1/projects/nope/')[0].status_code, 404)

    def test_books_blog_skills_services(self):
        _, d = self.get('/api/v1/books/')
        self.assertEqual([b['title'] for b in d['results']], ['Open Book'])
        self.assertEqual(d['results'][0]['download_price_pkr'], 200)
        for path in ('/api/v1/blog/?limit=3', '/api/v1/skills/', '/api/v1/services/', '/api/v1/estimate/options/'):
            self.assertEqual(self.get(path)[0].status_code, 200, path)

    def test_estimate_endpoint(self):
        t = EstimateOption.objects.filter(kind='type').first()
        r = self.client.post('/api/v1/estimate/', json.dumps({'type': t.pk, 'features': [], 'speed': EstimateOption.objects.filter(kind='speed').first().pk}), content_type='application/json')
        d = r.json()
        self.assertEqual(r.status_code, 200)
        self.assertLess(d['low'], d['high'])
        self.assertEqual(self.client.post('/api/v1/estimate/', 'not json', content_type='application/json').status_code, 400)
        self.assertEqual(self.client.post('/api/v1/estimate/', json.dumps({'type': 99999}), content_type='application/json').status_code, 400)
        self.assertEqual(self.client.get('/api/v1/estimate/').status_code, 405)

    def test_rate_limit(self):
        for _ in range(60):
            self.client.get('/api/v1/skills/')
        r = self.client.get('/api/v1/skills/')
        self.assertEqual(r.status_code, 429)

    def test_playground_page_lists_endpoints(self):
        r = self.client.get(reverse('playground:playground'))
        self.assertContains(r, '/api/v1/projects/{slug}/')
        self.assertContains(r, 'alpha-platform')
