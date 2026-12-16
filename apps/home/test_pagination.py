from django.core.paginator import Paginator
from django.template import Context, Template
from django.test import RequestFactory, TestCase
from django.urls import reverse


class PaginationTagTests(TestCase):
    """The shared {% paginate %} component used on every list (public site and dashboard)."""

    def render(self, page, query='', count=100, per=10, anchor=''):
        request = RequestFactory().get('/list/' + query)
        pg = Paginator(list(range(count)), per).get_page(page)
        a = f' "{anchor}"' if anchor else ''
        return Template('{% load pagination %}{% paginate page "Test pages"' + a + ' %}').render(Context({'page': pg, 'request': request}))

    def test_single_page_draws_nothing(self):
        self.assertEqual(self.render(1, count=5).strip(), '')

    def test_first_page_has_disabled_previous_and_numbered_pills(self):
        html = self.render(1)
        self.assertIn('aria-label="Test pages"', html)
        self.assertIn('Showing <b>1&ndash;10</b> of <b>100</b>', html)
        self.assertIn('pgn-prev is-disabled', html)
        self.assertIn('aria-current="page"', html)
        self.assertIn('rel="next"', html)
        self.assertNotIn('rel="prev"', html)

    def test_long_lists_are_elided(self):
        html = self.render(5, count=200)                    # 20 pages
        self.assertIn('pgn-gap', html)
        self.assertIn('aria-label="Page 20"', html)         # the last page is always reachable
        self.assertNotIn('aria-label="Page 12"', html)

    def test_last_page_has_disabled_next(self):
        html = self.render(10)
        self.assertIn('pgn-next is-disabled', html)
        self.assertIn('rel="prev"', html)
        self.assertIn('Showing <b>91&ndash;100</b>', html)

    def test_other_query_params_and_anchor_are_kept(self):
        html = self.render(1, '?q=django&c=en&page=1', anchor='library')
        self.assertIn('href="?q=django&amp;c=en&amp;page=2#library"', html)
        self.assertIn('data-target-id="library"', html)
        self.assertNotRegex(html, r'page=1(?!\d)')          # page 1 is the bare URL
        self.assertIn('href="?q=django"', self.render(3, '?q=django'))

    def test_old_pagination_markup_is_gone_everywhere(self):
        for name in ('books:index', 'blog:index'):
            html = self.client.get(reverse(name)).content.decode()
            self.assertNotIn('class="pagination"', html)
            self.assertNotIn('class="pg ', html)
