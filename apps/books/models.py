import secrets
from datetime import timedelta

from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

from apps.blog import markdown

from .storage import private_storage


def _lines(text):
    return [ln.strip(' \t-•*') for ln in (text or '').splitlines() if ln.strip(' \t-•*')]


def human_size(fieldfile):
    """'5.3 MB' / '75 KB' for a stored file, or '' when it is missing or unreadable."""
    try:
        size = fieldfile.size if fieldfile else 0
    except (OSError, ValueError):
        return ''
    if not size:
        return ''
    if size >= 1024 * 1024:
        return f'{size / 1024 / 1024:.1f} MB'
    return f'{max(1, round(size / 1024))} KB'


class BookFile:
    """One downloadable PDF of a book (Volume 1 is Book.pdf_file, the rest are BookVolume rows)."""

    def __init__(self, book, number, title, file, pages=None):
        self.book, self.number, self.title, self.file, self.pages = book, number, title, file, pages

    def __repr__(self):
        return f'<BookFile {self.book.slug} #{self.number}>'

    @property
    def size(self):
        return human_size(self.file)

    @property
    def filename(self):
        return f'{self.book.slug}-volume-{self.number}.pdf' if self.book.is_multi_volume else f'{self.book.slug}.pdf'

    def get_read_url(self):
        return reverse('books:volume_read', args=[self.book.slug, self.number])

    def get_download_url(self):
        return reverse('books:volume_download', args=[self.book.slug, self.number])


class Book(models.Model):
    LANGUAGES = [('en', 'English'), ('ur', 'Urdu'), ('rur', 'Roman Urdu')]

    title = models.CharField(max_length=160)
    slug = models.SlugField(max_length=120, unique=True, blank=True, help_text='Used in the URL. Leave empty to generate from the title.')
    subtitle = models.CharField(max_length=160, blank=True, help_text='Optional line under the title on the detail page.')
    author = models.CharField(max_length=80, blank=True, help_text='Author name shown on the book page. Leave empty to use your site name.')
    summary = models.CharField(max_length=220, help_text='Small description shown on the book card and in Google results.')
    description = models.TextField(blank=True, help_text='About the book. Markdown: ## headings, - lists, **bold**. Blank line starts a new paragraph.')
    purpose = models.TextField(blank=True, help_text='Why you wrote this book. What problem it solves.')
    audience = models.TextField(blank=True, help_text='Who will benefit from it. One per line, e.g. "Django beginners".')
    learn = models.TextField(blank=True, help_text='What the reader will learn. One per line.')
    language = models.CharField(max_length=3, choices=LANGUAGES, default='en')
    pages = models.PositiveIntegerField(null=True, blank=True, help_text='Number of pages (optional).')
    written_on = models.DateField(default=timezone.localdate, help_text='The date you wrote or finished the book.')
    cover_image = models.ImageField(upload_to='books/covers/', blank=True, null=True, help_text='Portrait cover (3:4). Without it a cover is generated from the title and accent colour.')
    cover_accent = models.CharField(max_length=7, default='#1f7a5a', help_text='Hex colour for the generated cover, e.g. #1f7a5a.')
    pdf_file = models.FileField(upload_to='books/pdf/', storage=private_storage, blank=True, null=True, help_text='The PDF visitors can download (Volume 1 when the book has several volumes). Max 50 MB.')
    first_volume_title = models.CharField(max_length=80, blank=True, help_text='Only for books with several volumes: name of the first one, e.g. "Volume 1: Basics". Leave empty for "Volume 1".')
    download_price = models.PositiveIntegerField('Download price (Rs)', default=200, help_text='Buyers pay this once to download. Reading online stays free. 0 = free download.')
    download_count = models.PositiveIntegerField(default=0, editable=False)
    published = models.BooleanField(default=True, help_text='Untick to hide from the public site.')
    featured = models.BooleanField(default=False, help_text='Show first in the books list.')
    meta_description = models.CharField(max_length=170, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-featured', '-written_on', '-id']

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:100] or 'book'
            slug, n = base, 2
            while Book.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base}-{n}'
                n += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('books:detail', args=[self.slug])

    def get_download_url(self):
        return reverse('books:download', args=[self.slug])

    def get_read_url(self):
        return reverse('books:read', args=[self.slug])

    # --- files: Volume 1 = pdf_file, Volume 2+ = BookVolume rows -------------------------------
    @property
    def files(self):
        out = []
        if self.pdf_file:
            out.append(BookFile(self, 1, '', self.pdf_file, self.pages))
        extras = [v for v in self.volumes.all() if v.pdf_file]
        extras.sort(key=lambda v: (v.order, v.pk))
        for v in extras:
            out.append(BookFile(self, len(out) + 1, v.title.strip(), v.pdf_file, v.pages))
        if len(out) > 1:
            out[0].title = self.first_volume_title.strip() or 'Volume 1'
            for f in out[1:]:
                f.title = f.title or f'Volume {f.number}'
        else:
            for f in out:
                f.title = f.title or self.title
        return out

    @property
    def volume_count(self):
        return len(self.files)

    @property
    def is_multi_volume(self):
        return self.volume_count > 1

    def get_file(self, number):
        for f in self.files:
            if f.number == number:
                return f
        return None

    @property
    def has_pdf(self):
        return self.volume_count > 0

    # --- names the redesigned (Xvera) book templates use; they map onto the real fields ---
    @property
    def can_read(self):
        return self.has_pdf

    @property
    def is_coming_soon(self):
        return not self.has_pdf

    @property
    def published_on(self):
        return self.written_on

    @property
    def category(self):
        return self.get_language_display()

    def get_status_display(self):
        return 'Published' if self.published else 'Draft'

    @property
    def pdf_size(self):
        """Human readable size of the PDF (Volume 1), or empty when missing."""
        return human_size(self.pdf_file)

    @property
    def files_summary(self):
        n = self.volume_count
        if n == 0:
            return 'No PDF'
        return f'{n} volumes' if n > 1 else (self.pdf_size or '1 PDF')

    @property
    def description_html(self):
        return markdown.render(self.description) if self.description else ''

    @property
    def audience_list(self):
        return _lines(self.audience)

    @property
    def learn_list(self):
        return _lines(self.learn)

    @property
    def purpose_paragraphs(self):
        return [p.strip() for p in (self.purpose or '').split('\n\n') if p.strip()]

    @property
    def approved_reviews(self):
        return [r for r in self.reviews.all() if r.approved]

    @property
    def rating_count(self):
        return len(self.approved_reviews)

    @property
    def rating_avg(self):
        rows = self.approved_reviews
        return round(sum(r.rating for r in rows) / len(rows), 1) if rows else 0

    @property
    def rating_stars(self):
        """Filled star count (0-5) for the average, rounded to the nearest whole star."""
        return int(round(self.rating_avg))

    @property
    def meta(self):
        return self.meta_description or self.summary

    @property
    def filename(self):
        return f'{self.slug}.pdf'


class BookVolume(models.Model):
    """Volume 2, 3, ... of a book. Volume 1 is the book's own PDF."""
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='volumes')
    title = models.CharField(max_length=80, blank=True, help_text='e.g. "Volume 2: Advanced". Leave empty for "Volume N".')
    pdf_file = models.FileField(upload_to='books/pdf/', storage=private_storage, help_text='PDF for this volume. Max 50 MB.')
    pages = models.PositiveIntegerField(null=True, blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f'{self.book} / {self.title or "volume"}'


class BookDownload(models.Model):
    """One row per human PDF download (staff and bots are not logged)."""
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='downloads')
    volume_no = models.PositiveSmallIntegerField(default=1, help_text='Which volume of the book was downloaded.')
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    country = models.CharField(max_length=2, blank=True)
    device = models.CharField(max_length=20, blank=True)
    browser = models.CharField(max_length=40, blank=True)
    os = models.CharField(max_length=40, blank=True)
    referrer = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.book} @ {self.created_at:%Y-%m-%d %H:%M}'


def _token():
    return secrets.token_urlsafe(24)


class PurchaseRequest(models.Model):
    """A visitor who paid for a download and sent the receipt. Staff approve or reject it."""
    PENDING, APPROVED, REJECTED = 'pending', 'approved', 'rejected'
    STATUSES = [(PENDING, 'Waiting'), (APPROVED, 'Approved'), (REJECTED, 'Rejected')]
    VALID_DAYS = 7
    DOWNLOADS_PER_FILE = 5

    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='purchases')
    name = models.CharField(max_length=80)
    phone = models.CharField('WhatsApp number', max_length=20)
    email = models.EmailField(blank=True)
    transaction_id = models.CharField(max_length=60, blank=True)
    receipt = models.ImageField(upload_to='receipts/%Y/%m/', storage=private_storage)
    amount = models.PositiveIntegerField()
    token = models.CharField(max_length=43, unique=True, default=_token, editable=False)
    status = models.CharField(max_length=8, choices=STATUSES, default=PENDING, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    downloads_used = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name}: {self.book}'

    def get_absolute_url(self):
        return reverse('books:order', args=[self.token])

    @property
    def expires_at(self):
        return self.approved_at + timedelta(days=self.VALID_DAYS) if self.approved_at else None

    @property
    def download_limit(self):
        return self.DOWNLOADS_PER_FILE * max(1, self.book.volume_count)

    @property
    def can_download(self):
        return (self.status == self.APPROVED and self.expires_at is not None
                and timezone.now() < self.expires_at and self.downloads_used < self.download_limit)


class BookReview(models.Model):
    """A visitor's published rating and comment, with an optional author reply."""
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name='reviews')
    name = models.CharField(max_length=60)
    rating = models.PositiveSmallIntegerField(default=5)
    text = models.TextField(max_length=800, blank=True)
    approved = models.BooleanField(default=True)
    owner_reply = models.TextField(max_length=800, blank=True)
    manage_token_hash = models.CharField(max_length=64, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name}: {self.rating}/5 on {self.book}'


class ReviewReply(models.Model):
    """A public comment or one-level response in a book review thread."""
    review = models.ForeignKey(BookReview, on_delete=models.CASCADE, related_name='replies')
    parent_reply = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.CASCADE, related_name='thread_replies')
    name = models.CharField(max_length=60)
    text = models.TextField(max_length=800)
    is_review_author = models.BooleanField(default=False)
    approved = models.BooleanField(default=True)
    manage_token_hash = models.CharField(max_length=64, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f'{self.name} commented on {self.review}'


class PaymentNotice(models.Model):
    """A payment message pushed to the webhook (bank / wallet SMS forwarder or merchant callback)."""
    transaction_id = models.CharField(max_length=60, unique=True)
    amount = models.PositiveIntegerField(default=0)
    sender = models.CharField(max_length=80, blank=True)
    raw = models.TextField(blank=True)
    matched = models.ForeignKey(PurchaseRequest, null=True, blank=True, on_delete=models.SET_NULL, related_name='notices')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.transaction_id}: Rs {self.amount}'
