from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from apps.blog.models import Post
from apps.books.models import Book
from apps.projects.models import Project


class SearchTests(TestCase):
    def setUp(self):
        cache.clear()
        Project.objects.create(title='Zebra Platform', summary='Inventory for zoos.', order=1)
        Project.objects.create(title='Zebra Draft', summary='x', published=False, order=2)
        Book.objects.create(title='Zebra Handbook', summary='All about stripes', download_price=0)
        Post.objects.create(title='Zebra caching notes', excerpt='Redis tips', body='x', published=True)

    def results(self, q):
        return self.client.get(reverse('sitesearch:search'), {'q': q}).json()['results']

    def test_finds_published_content_of_every_kind(self):
        found = {(r['type'], r['title']) for r in self.results('zebra')}
        self.assertIn(('Project', 'Zebra Platform'), found)
        self.assertIn(('Book', 'Zebra Handbook'), found)
        self.assertIn(('Article', 'Zebra caching notes'), found)
        self.assertNotIn('Zebra Draft', {r['title'] for r in self.results('zebra')})

    def test_pages_and_short_queries(self):
        self.assertIn('Book a call', {r['title'] for r in self.results('call')})
        self.assertEqual(self.results('z'), [])
        self.assertEqual(self.results(''), [])

    def test_rate_limit(self):
        for _ in range(90):
            self.client.get(reverse('sitesearch:search'), {'q': 'zebra'})
        self.assertEqual(self.client.get(reverse('sitesearch:search'), {'q': 'zebra'}).status_code, 429)

    def test_every_page_has_the_search_dialog(self):
        self.assertContains(self.client.get('/'), 'id="search-dlg"')
