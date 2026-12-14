import shutil
import tempfile
from datetime import date

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Book, BookDownload, BookVolume
from .views import PER_PAGE

User = get_user_model()
PDF = b'%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n'
TMP = tempfile.mkdtemp()


def make(title='Alpha Book', **kw):
    kw.setdefault('summary', 'A small summary.')
    kw.setdefault('download_price', 0)          # free unless a test is about paying
    return Book.objects.create(title=title, **kw)


@override_settings(MEDIA_ROOT=TMP, PRIVATE_MEDIA_ROOT=TMP + '/private')
class BookModelTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP, ignore_errors=True)

    def test_slug_unique_and_lists(self):
        a, b = make('Same Title'), make('Same Title')
        self.assertEqual(a.slug, 'same-title')
        self.assertEqual(b.slug, 'same-title-2')
        b.audience = '- Beginners\n\n* Writers\nStudents'
        b.learn = 'One\nTwo'
        self.assertEqual(b.audience_list, ['Beginners', 'Writers', 'Students'])
        self.assertEqual(b.learn_list, ['One', 'Two'])

    def test_ordering_featured_then_newest(self):
        old = make('Old', written_on=date(2020, 1, 1))
        new = make('New', written_on=date(2025, 1, 1))
        feat = make('Feat', written_on=date(2019, 1, 1), featured=True)
        self.assertEqual(list(Book.objects.all()), [feat, new, old])


@override_settings(MEDIA_ROOT=TMP, PRIVATE_MEDIA_ROOT=TMP + '/private')
class BookDashboardTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user('boss', 'b@example.com', 'pw12345!x', is_staff=True)
        self.client.login(username='boss', password='pw12345!x')
        self.new = reverse('dashboard:resource_new', args=['books'])

    def payload(self, **over):
        d = {'title': 'My Django Book', 'slug': '', 'subtitle': '', 'summary': 'Short text.', 'description': '## Hi\n\nBody.',
             'author': 'Muhammad Nouman', 'purpose': 'To teach.', 'audience': 'Beginners\nBackend devs', 'learn': 'ORM\nDRF', 'language': 'rur',
             'pages': '120', 'download_price': '200', 'written_on': '2026-03-05', 'cover_accent': '#3452e8', 'meta_description': '',
             'published': 'on', 'first_volume_title': '',
             'volumes-TOTAL_FORMS': '0', 'volumes-INITIAL_FORMS': '0', 'volumes-MIN_NUM_FORMS': '0', 'volumes-MAX_NUM_FORMS': '1000'}
        d.update(over)
        return d

    def test_list_and_form_render(self):
        self.assertContains(self.client.get(reverse('dashboard:resource_list', args=['books'])), 'Books')
        r = self.client.get(self.new)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'multipart/form-data')
        self.assertContains(r, 'name="pdf_file"')

    def test_create_with_pdf(self):
        pdf = SimpleUploadedFile('book.pdf', PDF, content_type='application/pdf')
        r = self.client.post(self.new, self.payload(pdf_file=pdf))
        self.assertEqual(r.status_code, 302)
        b = Book.objects.get()
        self.assertEqual(b.slug, 'my-django-book')
        self.assertTrue(b.has_pdf)
        self.assertEqual(b.written_on, date(2026, 3, 5))
        self.assertEqual(b.get_language_display(), 'Roman Urdu')
        self.assertContains(self.client.get(reverse('dashboard:resource_list', args=['books'])), 'My Django Book')

    def test_rejects_fake_pdf_and_wrong_extension(self):
        fake = SimpleUploadedFile('book.pdf', b'not a pdf at all', content_type='application/pdf')
        self.assertEqual(self.client.post(self.new, self.payload(pdf_file=fake)).status_code, 200)
        exe = SimpleUploadedFile('book.exe', PDF)
        self.assertEqual(self.client.post(self.new, self.payload(pdf_file=exe)).status_code, 200)
        self.assertEqual(Book.objects.count(), 0)

    def test_edit_keeps_existing_pdf_and_toggle_and_delete(self):
        pdf = SimpleUploadedFile('book.pdf', PDF, content_type='application/pdf')
        self.client.post(self.new, self.payload(pdf_file=pdf))
        b = Book.objects.get()
        edit = reverse('dashboard:resource_edit', args=['books', b.pk])
        self.assertEqual(self.client.post(edit, self.payload(title='Renamed', slug=b.slug)).status_code, 302)
        b.refresh_from_db()
        self.assertEqual(b.title, 'Renamed')
        self.assertTrue(b.has_pdf)                       # editing without re-uploading must not drop the PDF
        t = reverse('dashboard:resource_toggle', args=['books', b.pk, 'featured'])
        self.client.post(t)
        b.refresh_from_db()
        self.assertTrue(b.featured)
        self.client.post(reverse('dashboard:resource_delete', args=['books', b.pk]))
        self.assertEqual(Book.objects.count(), 0)

    def test_requires_staff(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.new).status_code, 302)


@override_settings(MEDIA_ROOT=TMP, PRIVATE_MEDIA_ROOT=TMP + '/private')
class BookPublicTests(TestCase):
    def setUp(self):
        self.pdf = SimpleUploadedFile('x.pdf', PDF, content_type='application/pdf')
        self.book = make('Public Book', purpose='Why I wrote it.', audience='Beginners\nWriters', learn='ORM\nDRF',
                         description='## About\n\nSome text.', pages=88, pdf_file=self.pdf)
        make('Draft Book', published=False)

    def test_index_lists_only_published_with_header_link(self):
        r = self.client.get(reverse('books:index'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Public Book')
        self.assertNotContains(r, 'Draft Book')
        self.assertContains(r, 'href="/books/"')                 # header link
        self.assertContains(r, 'bk-grid')

    def test_pagination_per_page(self):
        extra = 3
        for i in range(PER_PAGE + extra - 1):                    # + the one published book from setUp
            make(f'Filler {i:02d}', written_on=date(2024, 1, 1 + i % 28))
        p1 = self.client.get(reverse('books:index'))
        self.assertEqual(len(p1.context['books']), PER_PAGE)
        self.assertContains(p1, 'aria-label="Book pages"')
        p2 = self.client.get(reverse('books:index') + '?page=2')
        self.assertEqual(len(p2.context['books']), extra)
        self.assertEqual(self.client.get(reverse('books:index') + '?page=999').status_code, 200)

    def test_no_pagination_for_one_page(self):
        self.assertNotContains(self.client.get(reverse('books:index')), 'Book pages')

    def test_detail_sections(self):
        r = self.client.get(self.book.get_absolute_url())
        for text in ('Purpose of this book', 'Why I wrote it.', 'Who will benefit', 'Writers', 'What you will learn',
                     'Download PDF', 'Written on', '88', '"@type":"Book"'):
            self.assertContains(r, text)

    def test_draft_hidden_but_staff_preview(self):
        draft = Book.objects.get(title='Draft Book')
        self.assertEqual(self.client.get(draft.get_absolute_url()).status_code, 404)
        User.objects.create_user('s', 's@example.com', 'pw12345!x', is_staff=True)
        self.client.login(username='s', password='pw12345!x')
        self.assertContains(self.client.get(draft.get_absolute_url()), 'Draft preview')

    def test_download_counts_and_is_attachment(self):
        r = self.client.get(self.book.get_download_url(), HTTP_USER_AGENT=BROWSER)   # no user-agent counts as a bot
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r['Content-Type'], 'application/pdf')
        self.assertIn('attachment', r['Content-Disposition'])
        self.assertEqual(b''.join(r.streaming_content), PDF)
        self.book.refresh_from_db()
        self.assertEqual(self.book.download_count, 1)

    def test_download_404_without_pdf_or_for_draft(self):
        nopdf = make('No Pdf')
        self.assertEqual(self.client.get(nopdf.get_download_url()).status_code, 404)
        self.assertContains(self.client.get(nopdf.get_absolute_url()), 'PDF coming soon')
        draft = Book.objects.get(title='Draft Book')
        self.assertEqual(self.client.get(draft.get_download_url()).status_code, 404)

    def test_redesigned_list_and_detail_markup(self):
        self.assertContains(self.client.get(reverse('books:index')), 'class="bk-grid"')
        r = self.client.get(self.book.get_absolute_url())
        self.assertContains(r, 'bk-d-grid')
        self.assertContains(r, 'Read online')
        self.assertContains(r, self.book.get_read_url())

    def test_index_search_and_language_filter(self):
        make('Urdu Guide', language='ur')
        r = self.client.get(reverse('books:index') + '?q=Urdu')
        self.assertEqual([b.title for b in r.context['books']], ['Urdu Guide'])
        r = self.client.get(reverse('books:index') + '?c=ur')
        self.assertEqual([b.title for b in r.context['books']], ['Urdu Guide'])
        self.assertEqual(self.client.get(reverse('books:index') + '?c=zz').status_code, 200)   # unknown filter is ignored

    def test_sitemap_and_robots(self):
        sm = self.client.get('/sitemap.xml').content.decode()
        self.assertIn('/books/', sm)
        self.assertIn('/books/public-book/', sm)
        self.assertNotIn('draft-book', sm)
        self.assertIn('Disallow: /books/*/download/', self.client.get('/robots.txt').content.decode())


@override_settings(MEDIA_ROOT=TMP, PRIVATE_MEDIA_ROOT=TMP + '/private')
class SeedBooksTests(TestCase):
    def test_seed_is_idempotent_and_removable(self):
        from django.core.management import call_command
        mine = make('My Real Book')
        call_command('seed_books', verbosity=0)
        call_command('seed_books', verbosity=0)
        self.assertEqual(Book.objects.count(), 13)
        self.assertTrue(BookDownload.objects.filter(book__slug='dummy-django-interview-prep').exists())
        first = Book.objects.get(slug='dummy-django-interview-prep')
        self.assertTrue(first.pdf_file.name.endswith('.pdf'))
        r = self.client.get(reverse('books:index'))
        self.assertEqual(len(r.context['books']), PER_PAGE)      # 13 books: the rest is on page 2
        self.assertEqual(len(self.client.get(reverse('books:index') + '?page=2').context['books']), 13 - PER_PAGE)
        Book.objects.update(download_price=0)
        dl = self.client.get(first.get_download_url())
        self.assertTrue(b''.join(dl.streaming_content).startswith(b'%PDF-'))
        call_command('seed_books', '--remove', verbosity=0)
        self.assertEqual(list(Book.objects.all()), [mine])      # only the real book is left


BROWSER = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36'


@override_settings(MEDIA_ROOT=TMP, PRIVATE_MEDIA_ROOT=TMP + '/private')
class DownloadLogTests(TestCase):
    def setUp(self):
        self.book = make('Logged', pdf_file=SimpleUploadedFile('x.pdf', PDF, content_type='application/pdf'))

    def test_human_download_is_logged_with_details(self):
        r = self.client.get(self.book.get_download_url(), HTTP_USER_AGENT=BROWSER, HTTP_REFERER='https://google.com/search')
        self.assertEqual(r.status_code, 200)
        d = BookDownload.objects.get()
        self.assertEqual((d.book, d.device, d.browser), (self.book, 'desktop', 'Chrome'))
        self.assertTrue(d.ip)
        self.book.refresh_from_db()
        self.assertEqual(self.book.download_count, 1)

    def test_bots_and_staff_are_not_logged_but_still_served(self):
        r = self.client.get(self.book.get_download_url(), HTTP_USER_AGENT='Googlebot/2.1')
        self.assertEqual(r.status_code, 200)
        User.objects.create_user('s', 's@example.com', 'pw12345!x', is_staff=True)
        self.client.login(username='s', password='pw12345!x')
        self.client.get(self.book.get_download_url(), HTTP_USER_AGENT=BROWSER)
        self.assertEqual(BookDownload.objects.count(), 0)
        self.book.refresh_from_db()
        self.assertEqual(self.book.download_count, 0)

    def test_deleting_book_removes_its_log(self):
        self.client.get(self.book.get_download_url(), HTTP_USER_AGENT=BROWSER)
        self.book.delete()
        self.assertEqual(BookDownload.objects.count(), 0)


@override_settings(MEDIA_ROOT=TMP, PRIVATE_MEDIA_ROOT=TMP + '/private')
class DownloadDashboardTests(TestCase):
    def setUp(self):
        User.objects.create_user('boss', 'b@example.com', 'pw12345!x', is_staff=True)
        self.client.login(username='boss', password='pw12345!x')
        self.a = make('Book A', pdf_file=SimpleUploadedFile('a.pdf', PDF, content_type='application/pdf'))
        self.b = make('Book B')
        from django.utils import timezone
        from datetime import timedelta
        for i in range(3):
            BookDownload.objects.create(book=self.a, country='PK', device='mobile', browser='Chrome', os='Android', ip='1.2.3.4')
        BookDownload.objects.create(book=self.a, created_at=timezone.now() - timedelta(days=60), country='US', device='desktop', browser='Edge')
        BookDownload.objects.create(book=self.b, referrer='google.com')

    def test_overview_shows_counts_per_book(self):
        r = self.client.get(reverse('dashboard:book_downloads'))
        self.assertEqual(r.status_code, 200)
        rows = {x['book'].title: x for x in r.context['rows']}
        self.assertEqual((rows['Book A']['n'], rows['Book A']['total']), (3, 4))   # 30-day window vs all time
        self.assertEqual(rows['Book B']['n'], 1)
        self.assertEqual(r.context['rows'][0]['book'], self.a)                    # most downloaded first
        self.assertEqual(r.context['total']['all'], 5)
        self.assertContains(r, 'Book downloads')

    def test_all_time_range(self):
        r = self.client.get(reverse('dashboard:book_downloads') + '?range=all')
        self.assertEqual({x['book'].title: x['n'] for x in r.context['rows']}['Book A'], 4)

    def test_book_detail_page(self):
        r = self.client.get(reverse('dashboard:book_download_detail', args=[self.a.pk]) + '?range=all')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context['total']['all'], 4)
        self.assertEqual(r.context['in_range'], 4)
        self.assertEqual(len(r.context['daily']), 14)
        self.assertContains(r, 'Book A')
        self.assertEqual(self.client.get(reverse('dashboard:book_download_detail', args=[9999])).status_code, 404)

    def test_csv_export(self):
        r = self.client.get(reverse('dashboard:book_downloads_export') + f'?book={self.a.pk}&range=all')
        lines = r.content.decode().strip().splitlines()
        self.assertEqual(len(lines), 5)                                           # header + 4 rows
        self.assertTrue(all('Book A' in ln for ln in lines[1:]))

    def test_sidebar_link_and_staff_only(self):
        self.assertContains(self.client.get(reverse('dashboard:overview')), reverse('dashboard:book_downloads'))
        self.client.logout()
        self.assertEqual(self.client.get(reverse('dashboard:book_downloads')).status_code, 302)


@override_settings(MEDIA_ROOT=TMP, PRIVATE_MEDIA_ROOT=TMP + '/private')
class ReadOnlineAndAuthorTests(TestCase):
    def setUp(self):
        self.book = make('Readable', author='Aslam Khan', pdf_file=real_pdf())

    def test_detail_has_read_online_and_author(self):
        r = self.client.get(self.book.get_absolute_url())
        self.assertContains(r, 'Read online')
        self.assertContains(r, self.book.get_read_url())
        self.assertContains(r, 'Aslam Khan')
        self.assertContains(r, '"name":"Aslam Khan"')               # structured data names the real author

    def test_author_falls_back_to_site_name(self):
        other = make('Anon')
        self.assertContains(self.client.get(other.get_absolute_url()), 'Muhammad Nouman')
        self.assertContains(self.client.get(reverse('books:index')), 'Aslam Khan')

    def test_reader_page_shows_images_not_the_pdf(self):
        r = self.client.get(self.book.get_read_url(), HTTP_USER_AGENT=BROWSER)
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, '<iframe')
        self.assertContains(r, f'/books/{self.book.slug}/volume/1/page/1/?k=')
        self.assertEqual(BookDownload.objects.count(), 0)

    def test_old_public_pdf_addresses_are_gone(self):
        self.assertEqual(self.client.get(f'/books/{self.book.slug}/file/').status_code, 404)
        self.assertEqual(self.client.get('/media/' + self.book.pdf_file.name).status_code, 404)

    def test_no_pdf_and_drafts(self):
        nopdf = make('Nopdf')
        self.assertEqual(self.client.get(nopdf.get_read_url()).status_code, 404)
        self.assertNotContains(self.client.get(nopdf.get_absolute_url()), 'Read online')
        draft = make('Drafty', published=False, pdf_file=SimpleUploadedFile('d.pdf', PDF))
        self.assertEqual(self.client.get(draft.get_read_url()).status_code, 404)

    def test_robots_blocks_reader_urls(self):
        robots = self.client.get('/robots.txt').content.decode()
        self.assertIn('Disallow: /books/*/read/', robots)
        self.assertIn('Disallow: /books/order/', robots)

    def test_old_blue_default_moves_to_green(self):
        from importlib import import_module
        mig = import_module('apps.books.migrations.0003_book_author_alter_book_cover_accent')
        old = make('Old Blue', cover_accent='#3452e8')
        keep = make('Custom', cover_accent='#a1b2c3')
        from django.apps import apps as real_apps
        mig.blue_to_green(real_apps, None)
        old.refresh_from_db(); keep.refresh_from_db()
        self.assertEqual((old.cover_accent, keep.cover_accent), ('#1f7a5a', '#a1b2c3'))
        self.assertEqual(Book._meta.get_field('cover_accent').default, '#1f7a5a')


def vol_pdf(name='v.pdf'):
    return SimpleUploadedFile(name, PDF, content_type='application/pdf')


@override_settings(MEDIA_ROOT=TMP, PRIVATE_MEDIA_ROOT=TMP + '/private')
class MultiVolumeTests(TestCase):
    """A book can have Volume 1 (its own PDF) plus BookVolume rows for Volume 2, 3 ..."""

    def setUp(self):
        self.single = make('Single One', pdf_file=vol_pdf('one.pdf'))
        self.multi = make('Many Parts', pdf_file=real_pdf(), first_volume_title='Volume 1: Basics')
        BookVolume.objects.create(book=self.multi, title='Volume 2: Advanced', pdf_file=real_pdf(), pages=40, order=1)
        BookVolume.objects.create(book=self.multi, title='', pdf_file=real_pdf(), order=2)
        self.nopdf = make('No Files')

    def test_file_counts_and_titles(self):
        self.assertEqual(self.single.volume_count, 1)
        self.assertFalse(self.single.is_multi_volume)
        self.assertEqual(self.single.files_summary, self.single.pdf_size)
        self.assertEqual(self.multi.volume_count, 3)
        self.assertTrue(self.multi.is_multi_volume)
        self.assertEqual([f.title for f in self.multi.files], ['Volume 1: Basics', 'Volume 2: Advanced', 'Volume 3'])
        self.assertEqual([f.number for f in self.multi.files], [1, 2, 3])
        self.assertEqual(self.multi.files_summary, '3 volumes')
        self.assertEqual(self.nopdf.volume_count, 0)
        self.assertFalse(self.nopdf.has_pdf)

    def test_volumes_without_a_first_pdf_still_count(self):
        b = make('Only Extras')
        BookVolume.objects.create(book=b, pdf_file=vol_pdf('e.pdf'))
        self.assertEqual(b.volume_count, 1)
        self.assertEqual(b.files[0].number, 1)           # the first uploaded volume becomes Volume 1
        self.assertEqual(self.client.get(b.get_download_url()).status_code, 200)

    def test_card_single_downloads_multi_opens_detail(self):
        r = self.client.get(reverse('books:index'))
        self.assertContains(r, reverse('books:download', args=[self.single.slug]))
        self.assertNotContains(r, reverse('books:download', args=[self.multi.slug]))
        self.assertContains(r, f'{self.multi.get_absolute_url()}#volumes')
        self.assertContains(r, '3 volumes')

    def test_detail_single_has_direct_buttons_and_no_volume_list(self):
        r = self.client.get(self.single.get_absolute_url())
        self.assertContains(r, 'Read online')
        self.assertContains(r, 'Download PDF')
        self.assertNotContains(r, 'id="volumes"')

    def test_detail_multi_lists_every_volume_with_links(self):
        r = self.client.get(self.multi.get_absolute_url())
        self.assertContains(r, 'id="volumes"')
        for f in self.multi.files:
            self.assertContains(r, f.title)
            self.assertContains(r, f.get_read_url())
            self.assertContains(r, f.get_download_url())
        self.assertContains(r, '40 pages')

    def test_each_volume_downloads_reads_and_streams(self):
        for f in self.multi.files:
            dl = self.client.get(f.get_download_url())
            self.assertEqual(dl.status_code, 200)
            self.assertIn(f'{self.multi.slug}-volume-{f.number}.pdf', dl['Content-Disposition'])
            self.assertTrue(b''.join(dl.streaming_content).startswith(b'%PDF-'))
            rd = self.client.get(f.get_read_url())
            self.assertEqual(rd.status_code, 200)
            self.assertContains(rd, f'/volume/{f.number}/page/')

    def test_single_book_keeps_old_urls_and_filename(self):
        dl = self.client.get(self.single.get_download_url())
        self.assertIn(f'{self.single.slug}.pdf', dl['Content-Disposition'])
        self.assertNotIn('volume', dl['Content-Disposition'])
        self.assertEqual(self.client.get(self.single.get_read_url()).status_code, 200)

    def test_out_of_range_volume_is_404(self):
        for name in ('volume_download', 'volume_read'):
            self.assertEqual(self.client.get(reverse(f'books:{name}', args=[self.multi.slug, 4])).status_code, 404)
            self.assertEqual(self.client.get(reverse(f'books:{name}', args=[self.single.slug, 2])).status_code, 404)

    def test_reader_has_previous_and_next_links(self):
        mid = self.client.get(self.multi.files[1].get_read_url())
        self.assertContains(mid, self.multi.files[0].get_read_url())
        self.assertContains(mid, self.multi.files[2].get_read_url())
        first = self.client.get(self.multi.files[0].get_read_url())
        self.assertNotContains(first, '&larr; Volume')

    def test_download_log_records_the_volume(self):
        ua = {'HTTP_USER_AGENT': BROWSER}
        self.client.get(self.multi.files[1].get_download_url(), **ua)
        self.client.get(self.multi.files[2].get_download_url(), **ua)
        self.client.get(self.single.get_download_url(), **ua)
        self.assertEqual(sorted(BookDownload.objects.filter(book=self.multi).values_list('volume_no', flat=True)), [2, 3])
        self.assertEqual(BookDownload.objects.get(book=self.single).volume_no, 1)
        self.multi.refresh_from_db()
        self.assertEqual(self.multi.download_count, 2)

    def test_drafts_hide_volumes_from_visitors(self):
        draft = make('Draft Parts', published=False, pdf_file=vol_pdf('d1.pdf'))
        BookVolume.objects.create(book=draft, pdf_file=vol_pdf('d2.pdf'))
        self.assertEqual(self.client.get(draft.files[1].get_download_url()).status_code, 404)

    def test_missing_file_on_disk_is_404_not_500(self):
        import os
        os.remove(self.multi.files[1].file.path)
        self.assertEqual(self.client.get(self.multi.files[1].get_download_url()).status_code, 404)
        self.assertEqual(self.client.get(self.multi.get_absolute_url()).status_code, 200)   # page still renders


@override_settings(MEDIA_ROOT=TMP, PRIVATE_MEDIA_ROOT=TMP + '/private')
class VolumeDashboardTests(TestCase):
    def setUp(self):
        User.objects.create_user('boss', 'b@example.com', 'pw12345!x', is_staff=True)
        self.client.login(username='boss', password='pw12345!x')
        self.new = reverse('dashboard:resource_new', args=['books'])

    def payload(self, **over):
        d = {'title': 'Big Book', 'slug': '', 'subtitle': '', 'author': '', 'summary': 'Short.', 'description': '', 'purpose': '',
             'audience': '', 'learn': '', 'language': 'en', 'pages': '', 'download_price': '200', 'written_on': '2026-03-05', 'cover_accent': '#1f7a5a',
             'meta_description': '', 'published': 'on', 'first_volume_title': '',
             'volumes-TOTAL_FORMS': '0', 'volumes-INITIAL_FORMS': '0', 'volumes-MIN_NUM_FORMS': '0', 'volumes-MAX_NUM_FORMS': '1000'}
        d.update(over)
        return d

    def test_form_shows_the_volumes_section(self):
        r = self.client.get(self.new)
        self.assertContains(r, 'More volumes')
        self.assertContains(r, 'volumes-TOTAL_FORMS')

    def test_add_book_with_two_extra_volumes(self):
        data = self.payload(pdf_file=vol_pdf('one.pdf'), first_volume_title='Part One', **{
            'volumes-TOTAL_FORMS': '2',
            'volumes-0-title': 'Part Two', 'volumes-0-pdf_file': vol_pdf('two.pdf'), 'volumes-0-pages': '30', 'volumes-0-order': '1',
            'volumes-1-title': '', 'volumes-1-pdf_file': vol_pdf('three.pdf'), 'volumes-1-pages': '', 'volumes-1-order': '2'})
        r = self.client.post(self.new, data)
        self.assertEqual(r.status_code, 302, getattr(r, 'context', None) and r.context['fsets'][0]['set'].errors)
        book = Book.objects.get(title='Big Book')
        self.assertEqual(book.volume_count, 3)
        self.assertEqual([f.title for f in book.files], ['Part One', 'Part Two', 'Volume 3'])
        self.assertEqual(self.client.get(book.get_absolute_url()).status_code, 200)
        listing = self.client.get(reverse('dashboard:resource_list', args=['books']))
        self.assertContains(listing, '3 volumes')

    def test_volume_must_be_a_real_pdf(self):
        bad = SimpleUploadedFile('fake.pdf', b'not a pdf at all', content_type='application/pdf')
        data = self.payload(**{'volumes-TOTAL_FORMS': '1', 'volumes-0-pdf_file': bad, 'volumes-0-order': '1'})
        r = self.client.post(self.new, data)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Book.objects.count(), 0)
        self.assertContains(r, 'not a valid PDF')

    def test_edit_can_remove_a_volume_and_page_falls_back_to_single(self):
        book = make('Two Parts', pdf_file=vol_pdf('a.pdf'))
        vol = BookVolume.objects.create(book=book, title='Volume 2', pdf_file=vol_pdf('b.pdf'), order=1)
        url = reverse('dashboard:resource_edit', args=['books', book.pk])
        self.assertContains(self.client.get(url), 'Volume 2')
        data = self.payload(title='Two Parts', **{
            'volumes-TOTAL_FORMS': '1', 'volumes-INITIAL_FORMS': '1',
            'volumes-0-id': str(vol.pk), 'volumes-0-book': str(book.pk), 'volumes-0-title': 'Volume 2', 'volumes-0-order': '1',
            'volumes-0-DELETE': 'on'})
        self.assertEqual(self.client.post(url, data).status_code, 302)
        book = Book.objects.get(pk=book.pk)
        self.assertEqual(book.volume_count, 1)
        self.assertFalse(book.is_multi_volume)

    def test_downloads_page_and_csv_show_the_volume(self):
        book = make('Counted', pdf_file=vol_pdf('c1.pdf'))
        BookVolume.objects.create(book=book, pdf_file=vol_pdf('c2.pdf'), order=1)
        BookDownload.objects.create(book=book, volume_no=2, country='PK', device='desktop', browser='Chrome', os='Linux')
        page = self.client.get(reverse('dashboard:book_downloads'))
        self.assertContains(page, 'Volume 2')
        csv = self.client.get(reverse('dashboard:book_downloads_export')).content.decode()
        self.assertIn('volume', csv.splitlines()[0])
        self.assertIn('Counted,2,', csv)
        self.assertEqual(self.client.get(reverse('dashboard:book_download_detail', args=[book.pk])).status_code, 200)


@override_settings(MEDIA_ROOT=TMP, PRIVATE_MEDIA_ROOT=TMP + '/private')
class SeedVolumesTests(TestCase):
    def test_dummy_multi_volume_books(self):
        from django.core.management import call_command
        call_command('seed_books', verbosity=0)
        call_command('seed_books', verbosity=0)                    # idempotent: no duplicate volumes
        py = Book.objects.get(slug='dummy-python-basics-urdu')
        drf = Book.objects.get(slug='dummy-drf-zero-to-hero')
        self.assertEqual((py.volume_count, drf.volume_count), (3, 2))
        self.assertEqual(Book.objects.get(slug='dummy-git-for-teams').volume_count, 1)
        Book.objects.update(download_price=0)
        for f in py.files:
            self.assertTrue(b''.join(self.client.get(f.get_download_url()).streaming_content).startswith(b'%PDF-'))
        call_command('seed_books', '--remove', verbosity=0)
        self.assertEqual(BookVolume.objects.count(), 0)


def real_pdf():
    import pymupdf
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), 'Hello')
    doc.new_page()
    return SimpleUploadedFile('real.pdf', doc.tobytes(), content_type='application/pdf')


def receipt():
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new('RGB', (20, 20), 'white').save(buf, 'PNG')
    return SimpleUploadedFile('r.png', buf.getvalue(), content_type='image/png')


@override_settings(MEDIA_ROOT=TMP, PRIVATE_MEDIA_ROOT=TMP + '/private')
class PaidDownloadTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.book = make('Paid', download_price=200, pdf_file=real_pdf())
        User.objects.create_user('boss', 'b@example.com', 'pw12345!x', is_staff=True)

    def order(self):
        r = self.client.post(reverse('books:buy', args=[self.book.slug]),
                             {'name': 'Ali', 'phone': '0300 1234567', 'receipt': receipt()})
        self.assertEqual(r.status_code, 302)
        return self.book.purchases.get()

    def act(self, order, action):
        self.client.login(username='boss', password='pw12345!x')
        self.client.post(reverse('dashboard:book_order_action', args=[order.pk, action]))
        self.client.logout()

    def test_no_download_without_approval(self):
        url = self.book.get_download_url()
        self.assertRedirects(self.client.get(url), reverse('books:buy', args=[self.book.slug]))
        self.assertRedirects(self.client.get(url + '?order=wrong'), reverse('books:buy', args=[self.book.slug]))
        order = self.order()
        self.assertRedirects(self.client.get(url + f'?order={order.token}'), order.get_absolute_url())
        self.act(order, 'reject')
        self.assertRedirects(self.client.get(url + f'?order={order.token}'), order.get_absolute_url())

    def test_approved_buyer_downloads_until_limit_or_expiry(self):
        from datetime import timedelta
        order = self.order()
        self.act(order, 'approve')
        url = self.book.files[0].get_download_url() + f'?order={order.token}'
        self.assertContains(self.client.get(order.get_absolute_url()), url)
        for _ in range(order.DOWNLOADS_PER_FILE):
            self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get(url).status_code, 302)
        order.refresh_from_db()
        order.downloads_used, order.approved_at = 0, order.approved_at - timedelta(days=8)
        order.save()
        self.assertEqual(self.client.get(url).status_code, 302)

    def test_token_of_another_book_does_not_work(self):
        order = self.order()
        self.act(order, 'approve')
        other = make('Other', download_price=200, pdf_file=real_pdf())
        self.assertEqual(self.client.get(other.get_download_url() + f'?order={order.token}').status_code, 302)

    def test_page_images_need_the_reader_key(self):
        r = self.client.get(self.book.get_read_url())
        self.assertEqual(r.context['total_pages'], 2)
        base = reverse('books:page', args=[self.book.slug, 1, 1])
        self.assertEqual(self.client.get(base).status_code, 403)
        img = self.client.get(base, {'k': r.context['key']})
        self.assertEqual(img['Content-Type'], 'image/jpeg')
        self.assertTrue(img.content.startswith(b'\xff\xd8'))

    def test_receipts_are_staff_only(self):
        url = self.order().receipt.url
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.login(username='boss', password='pw12345!x')
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertContains(self.client.get(reverse('dashboard:book_orders')), 'Ali')
        self.assertEqual(self.client.get('/books/private/../core/settings.py').status_code, 404)

    def test_download_click_shows_account_details_from_settings(self):
        from apps.siteconfig.models import SiteSettings
        s = SiteSettings.load()
        s.payment_title, s.payment_number, s.payment_method = 'Test Holder', 'TEST-0000', 'TestPay'
        s.payment_details, s.payment_qr = 'Pay then upload.', receipt()
        s.save()
        r = self.client.get(self.book.get_download_url(), follow=True)
        for text in ('Test Holder', 'TEST-0000', 'TestPay', 'Pay then upload.', s.payment_qr.url):
            self.assertContains(r, text)
