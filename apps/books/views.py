from django.core.paginator import Paginator
from django.db.models import F, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, render
from django.views.decorators.clickjacking import xframe_options_sameorigin

from django.conf import settings

from apps.analytics.utils import anonymize_ip, client_ip, country_and_city, parse_ua, referrer_domain

from .models import Book, BookDownload

PER_PAGE = 10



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


def download(request, slug, n=1):
    """Download volume n (1 for a single-PDF book). Counted once per human download."""
    book = get_object_or_404(_visible(request), slug=slug)
    vol = _volume_or_404(book, n)
    handle = _open_pdf(vol)
    if not request.user.is_staff:
        _log_download(request, book, n)
    resp = FileResponse(handle, as_attachment=True, filename=vol.filename, content_type='application/pdf')
    resp['X-Robots-Tag'] = 'noindex'
    return resp


def read(request, slug, n=1):
    """Reader page: the PDF opens inside the site, nothing is downloaded or counted."""
    book = get_object_or_404(_visible(request), slug=slug)
    vol = _volume_or_404(book, n)
    files = book.files
    return render(request, 'books/read.html', {
        'book': book, 'vol': vol, 'files': files, 'is_preview': not book.published,
        'prev_vol': files[n - 2] if n > 1 else None, 'next_vol': files[n] if n < len(files) else None,
    })


@xframe_options_sameorigin
def file(request, slug, n=1):
    """The PDF shown inline (used by the reader page's frame and 'open in new tab')."""
    book = get_object_or_404(_visible(request), slug=slug)
    vol = _volume_or_404(book, n)
    resp = FileResponse(_open_pdf(vol), as_attachment=False, filename=vol.filename, content_type='application/pdf')
    resp['X-Robots-Tag'] = 'noindex'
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
