from django.contrib.auth.decorators import user_passes_test
from django.core import signing
from django.core.cache import cache
from django.core.exceptions import SuspiciousFileOperation
from django.core.mail import send_mail
from django.core.paginator import Paginator
from django.db.models import F, Q
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.cache import never_cache

from django.conf import settings

from apps.analytics.utils import anonymize_ip, client_ip, country_and_city, parse_ua, referrer_domain

from apps.siteconfig.models import SiteSettings

from . import pages
from .forms import PurchaseForm
from .models import Book, BookDownload, PurchaseRequest
from .storage import private_storage

PER_PAGE = 10
PAGE_KEY_AGE = 3 * 60 * 60   # seconds a reader's page links keep working
PAGES_PER_MINUTE = 120       # per visitor, slows down bulk copying
ORDERS_PER_HOUR = 5


def _over_limit(request, kind, limit, window):
    key = f'{kind}:{client_ip(request) or "unknown"}'
    cache.add(key, 0, window)
    try:
        return cache.incr(key) > limit
    except ValueError:
        return False


def _signer():
    return signing.TimestampSigner(salt='books.page')



def _visible(request):
    qs = Book.objects.all()
    if not request.user.is_staff:
        qs = qs.filter(published=True)
    return qs


def index(request):
    base = Book.objects.filter(published=True).prefetch_related('volumes')
    # Category pills = the languages that actually have a published book.
    present = set(base.values_list('language', flat=True))
    categories = [{'slug': code, 'name': label} for code, label in Book.LANGUAGES if code in present]
    active = request.GET.get('c', '')
    if active not in present:
        active = ''
    q = request.GET.get('q', '').strip()[:80]
    qs = base
    if active:
        qs = qs.filter(language=active)
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(summary__icontains=q) | Q(subtitle__icontains=q) | Q(author__icontains=q))
    page = Paginator(qs, PER_PAGE).get_page(request.GET.get('page'))
    return render(request, 'books/index.html', {
        'page': page, 'books': page.object_list, 'total': page.paginator.count,
        'categories': categories if len(categories) > 1 else [], 'active_category': active, 'q': q,
    })


def detail(request, slug):
    book = get_object_or_404(_visible(request), slug=slug)
    others = list(Book.objects.filter(published=True).exclude(pk=book.pk).prefetch_related('volumes')[:3])
    return render(request, 'books/detail.html', {
        'book': book, 'others': others, 'is_preview': not book.published,
    })


def _volume_or_404(book, number):
    vol = book.get_file(number)
    if vol is None:
        raise Http404('This book has no such PDF.')
    return vol


def _open_pdf(vol):
    try:
        return vol.file.open('rb')
    except (OSError, ValueError):
        raise Http404('The PDF file is missing.')


@never_cache
def download(request, slug, n=1):
    """Download volume n. Only for staff, free books, or a buyer whose receipt was approved."""
    book = get_object_or_404(_visible(request), slug=slug)
    vol = _volume_or_404(book, n)
    order = None
    if not request.user.is_staff and book.download_price:
        token = request.GET.get('order', '')[:43]
        order = PurchaseRequest.objects.filter(book=book, token=token).first() if token else None
        if order is None:
            return redirect('books:buy', book.slug)
        if not order.can_download:
            return redirect(order)
    handle = _open_pdf(vol)
    if order:
        PurchaseRequest.objects.filter(pk=order.pk).update(downloads_used=F('downloads_used') + 1)
    if not request.user.is_staff:
        _log_download(request, book, n)
    resp = FileResponse(handle, as_attachment=True, filename=vol.filename, content_type='application/pdf')
    resp['X-Robots-Tag'] = 'noindex'
    return resp


def read(request, slug, n=1):
    """Reader page: pages are shown as watermarked images, the PDF is never sent."""
    book = get_object_or_404(_visible(request), slug=slug)
    vol = _volume_or_404(book, n)
    files = book.files
    _open_pdf(vol).close()
    total = pages.page_count(vol.file.path)
    key = _signer().sign(f'{book.pk}.{n}')
    return render(request, 'books/read.html', {
        'book': book, 'vol': vol, 'files': files, 'is_preview': not book.published,
        'page_numbers': range(1, total + 1), 'total_pages': total, 'key': key,
        'prev_vol': files[n - 2] if n > 1 else None, 'next_vol': files[n] if n < len(files) else None,
    })


def page_image(request, slug, n, page):
    book = get_object_or_404(_visible(request), slug=slug)
    try:
        ok = _signer().unsign(request.GET.get('k', ''), max_age=PAGE_KEY_AGE) == f'{book.pk}.{n}'
    except signing.BadSignature:
        ok = False
    if not ok:
        return HttpResponse('Open this book from its reading page.', status=403)
    if not request.user.is_staff and _over_limit(request, 'book-page', PAGES_PER_MINUTE, 60):
        return HttpResponse('Too many pages at once. Wait a minute.', status=429)
    vol = _volume_or_404(book, n)
    _open_pdf(vol).close()
    if not 1 <= page <= pages.page_count(vol.file.path):
        raise Http404('No such page.')
    resp = HttpResponse(pages.render(vol.file.path, page), content_type='image/jpeg')
    resp['Cache-Control'] = 'private, max-age=3600'
    resp['X-Robots-Tag'] = 'noindex, noimageindex'
    resp['Cross-Origin-Resource-Policy'] = 'same-origin'
    return resp


def buy(request, slug):
    """Payment instructions plus the receipt upload form."""
    book = get_object_or_404(_visible(request), slug=slug)
    if not book.has_pdf:
        raise Http404('This book has no PDF.')
    if not book.download_price:
        return redirect(book)
    form = PurchaseForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        if _over_limit(request, 'book-order', ORDERS_PER_HOUR, 3600):
            form.add_error(None, 'Too many requests. Please try again after an hour.')
        else:
            order = form.save(commit=False)
            order.book, order.amount = book, book.download_price
            order.save()
            _notify_owner(order)
            return redirect(order)
    return render(request, 'books/buy.html', {'book': book, 'form': form})


@never_cache
def order_status(request, token):
    """The buyer's private page: waiting, approved (with download buttons) or rejected."""
    order = get_object_or_404(PurchaseRequest.objects.select_related('book'), token=token)
    resp = render(request, 'books/order.html', {'order': order, 'book': order.book})
    resp['X-Robots-Tag'] = 'noindex'
    resp['Referrer-Policy'] = 'no-referrer'
    return resp


def _notify_owner(order):
    email = SiteSettings.load().email
    if email:
        send_mail(f'New payment receipt: {order.book.title}',
                  f'{order.name} ({order.phone}) sent a receipt for Rs {order.amount}. Check it in the dashboard under Book orders.',
                  None, [email], fail_silently=True)


@user_passes_test(lambda u: u.is_active and u.is_staff)
@xframe_options_sameorigin
def staff_file(request, name):
    """PDFs and receipts for the dashboard only."""
    storage = private_storage()
    try:
        handle = storage.open(name, 'rb')
    except (OSError, ValueError, SuspiciousFileOperation):
        raise Http404('File not found.')
    resp = FileResponse(handle, filename=name.rsplit('/', 1)[-1])
    resp['Cache-Control'] = 'private, no-store'
    return resp


def _log_download(request, book, volume_no=1):
    ua = request.META.get('HTTP_USER_AGENT', '')
    device, browser, os_name, is_bot = parse_ua(ua)
    if is_bot:
        return
    ip = client_ip(request)
    country, _city = country_and_city(request, ip)
    if getattr(settings, 'ANALYTICS_ANONYMIZE_IP', False):
        ip = anonymize_ip(ip)
    try:
        ref = referrer_domain(request.META.get('HTTP_REFERER', ''), request.get_host()) or ''
    except Exception:
        ref = ''
    BookDownload.objects.create(book=book, volume_no=volume_no, ip=ip, country=(country or '')[:2], device=device[:20],
                                browser=(browser or '')[:40], os=(os_name or '')[:40], referrer=ref[:200])
    Book.objects.filter(pk=book.pk).update(download_count=F('download_count') + 1)
