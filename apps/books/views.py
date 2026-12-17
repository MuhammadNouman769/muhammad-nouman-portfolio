from django.contrib.auth.decorators import user_passes_test
import hashlib
import hmac
import json
import secrets
import re

from django.core import signing
from django.core.cache import cache
from django.core.exceptions import SuspiciousFileOperation
from django.core.mail import send_mail
from django.core.paginator import Paginator
from django.db.models import Avg, Count, F, Prefetch, Q
from django.contrib import messages
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from django.conf import settings

from apps.analytics.utils import anonymize_ip, client_ip, country_and_city, parse_ua, referrer_domain
from apps.engagement.views import attach_reactions

from apps.siteconfig.models import SiteSettings

from . import pages
from .forms import PurchaseForm, ReviewForm, ReviewReplyForm
from .models import Book, BookDownload, BookReview, PaymentNotice, PurchaseRequest, ReviewReply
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
    base = Book.objects.filter(published=True).prefetch_related('volumes', 'reviews')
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
    others = list(Book.objects.filter(published=True).exclude(pk=book.pk).prefetch_related('volumes', 'reviews')[:3])
    visible_replies = ReviewReply.objects.filter(approved=True).prefetch_related(
        Prefetch('thread_replies', queryset=ReviewReply.objects.filter(approved=True)))
    visible_reviews = BookReview.objects.filter(approved=True).prefetch_related(
        Prefetch('replies', queryset=visible_replies.filter(parent_reply__isnull=True)))
    book = Book.objects.prefetch_related(
        Prefetch('reviews', queryset=visible_reviews)).get(pk=book.pk)
    reviews = book.approved_reviews[:20]
    reply_objects = [
        reply
        for review in reviews
        for comment in review.replies.all()
        for reply in (comment, *comment.thread_replies.all())
    ]
    attach_reactions(request, [book, *reviews, *reply_objects])
    return render(request, 'books/detail.html', {
        'book': book, 'others': others, 'is_preview': not book.published, 'review_form': ReviewForm(),
        'reviews': reviews,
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
    site = SiteSettings.load()
    form = PurchaseForm(request.POST or None, request.FILES or None, require_txn=bool(site.payment_webhook_secret))
    if request.method == 'POST' and form.is_valid():
        if _over_limit(request, 'book-order', ORDERS_PER_HOUR, 3600):
            form.add_error(None, 'Too many requests. Please try again after an hour.')
        else:
            order = form.save(commit=False)
            order.book, order.amount = book, book.download_price
            order.save()
            _try_auto_approve(order)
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


# ---------------------------------------------------------------- reviews
@require_POST
def review(request, slug):
    book = get_object_or_404(_visible(request), slug=slug)
    form = ReviewForm(request.POST)
    wants_json = request.headers.get('accept') == 'application/json'
    if not form.is_valid():
        if wants_json:
            return JsonResponse({'ok': False, 'errors': form.errors.get_json_data()}, status=400)
        messages.error(request, 'Please enter your name and a rating from 1 to 5.')
    elif _over_limit(request, 'book-review', 3, 3600):
        if wants_json:
            return JsonResponse({'ok': False, 'message': 'Too many reviews from this connection. Please try again later.'}, status=429)
        messages.error(request, 'Too many reviews from this connection. Please try again later.')
    else:
        r = form.save(commit=False)
        r.book, r.ip_address = book, client_ip(request)
        token = secrets.token_urlsafe(32)
        r.manage_token_hash = _manage_token_hash(token)
        r.save()
        email = SiteSettings.load().email
        if email:
            send_mail(f'New book review: {book.title}', f'{r.name} rated it {r.rating}/5.\n\n{r.text}\n\nManage it in the dashboard under Book reviews.', None, [email], fail_silently=True)
        response_data = {
            'ok': True,
            'review': _review_json(r, request),
            'manage_token': token,
            'manage_url': f'{book.get_absolute_url()}#manage-review-{r.pk}-{token}',
        }
        if wants_json:
            summary = BookReview.objects.filter(book=book, approved=True).aggregate(
                average=Avg('rating'), count=Count('pk'))
            average = round(summary['average'] or 0, 1)
            response_data.update({
                'rating_avg': average,
                'rating_count': summary['count'],
                'rating_stars': int(round(average)),
            })
            return JsonResponse(response_data, status=201)
        return render(request, 'books/review_created.html', {
            'book': book, 'manage_url': response_data['manage_url'], 'kind': 'review',
        })
    return redirect(book.get_absolute_url() + '#reviews')


def _manage_token_hash(token):
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def _like_button_html(request, target_type, obj):
    attach_reactions(request, [obj])
    return render_to_string(
        'engagement/_like_button.html',
        {
            'target_type': target_type,
            'target_id': obj.pk,
            'like_count': obj.like_count,
            'liked': obj.liked_by_visitor,
        },
        request=request,
    )


def _owns_content(obj, token):
    return bool(token and obj.manage_token_hash and hmac.compare_digest(
        obj.manage_token_hash, _manage_token_hash(token)))


def _review_json(review, request):
    return {
        'id': review.pk,
        'name': review.name,
        'rating': review.rating,
        'text': review.text,
        'date': timezone.localtime(review.created_at).strftime('%d %b %Y'),
        'manage_url': reverse('books:detail', args=[review.book.slug]) + f'#review-{review.pk}',
        'manage_endpoint': reverse('books:review_manage', args=[review.book.slug, review.pk]),
        'reply_endpoint': reverse('books:reply', args=[review.book.slug, review.pk]),
        'owner_reply': review.owner_reply,
        'like_html': _like_button_html(request, 'book-review', review),
        'replies': [_reply_json(reply, request) for reply in review.replies.all()
                    if reply.approved and reply.parent_reply_id is None],
    }


def _review_summary(book):
    summary = BookReview.objects.filter(book=book, approved=True).aggregate(
        average=Avg('rating'), count=Count('pk'))
    average = round(summary['average'] or 0, 1)
    return {
        'rating_avg': average,
        'rating_count': summary['count'],
        'rating_stars': int(round(average)),
    }


def _reply_json(reply, request):
    return {
        'id': reply.pk,
        'parent_id': reply.parent_reply_id,
        'name': reply.name,
        'text': reply.text,
        'is_review_author': reply.is_review_author,
        'date': timezone.localtime(reply.created_at).strftime('%d %b %Y'),
        'like_html': _like_button_html(request, 'book-reply', reply),
        'manage_endpoint': reverse('books:reply_manage', args=[reply.review.book.slug, reply.pk]),
        'thread_replies': [_reply_json(item, request) for item in reply.thread_replies.all() if item.approved]
        if reply.parent_reply_id is None else [],
    }


@require_POST
def manage_review(request, slug, pk):
    book = get_object_or_404(_visible(request), slug=slug)
    review = get_object_or_404(BookReview, pk=pk, book=book)
    if not _owns_content(review, request.POST.get('manage_token', '')):
        return JsonResponse({'ok': False, 'message': 'This private review link is invalid.'}, status=403)
    action = request.POST.get('action')
    if action == 'delete':
        review.delete()
        return JsonResponse({'ok': True, 'deleted': True, **_review_summary(book)})
    if action != 'edit':
        return JsonResponse({'ok': False, 'message': 'Choose edit or delete.'}, status=400)
    form = ReviewForm(request.POST, instance=review)
    if not form.is_valid():
        return JsonResponse({'ok': False, 'errors': form.errors.get_json_data()}, status=400)
    form.save()
    return JsonResponse({'ok': True, 'review': _review_json(review, request), **_review_summary(book)})


@require_POST
def reply(request, slug, pk):
    book = get_object_or_404(_visible(request), slug=slug)
    review = get_object_or_404(BookReview, pk=pk, book=book, approved=True)
    parent_id = request.POST.get('parent_reply', '').strip()
    parent = None
    if parent_id:
        parent = get_object_or_404(
            ReviewReply, pk=parent_id, review=review, approved=True, parent_reply__isnull=True)
    review_token = request.POST.get('review_manage_token', '').strip()
    is_review_author = bool(review_token)
    if is_review_author and (parent is None or not _owns_content(review, review_token)):
        return JsonResponse({'ok': False, 'message': 'This private review link is invalid.'}, status=403)
    form_data = request.POST.copy()
    if is_review_author:
        form_data['name'] = review.name
    form = ReviewReplyForm(form_data)
    if not form.is_valid():
        return JsonResponse({'ok': False, 'errors': form.errors.get_json_data()}, status=400)
    if _over_limit(request, f'book-review-reply:{review.pk}', 20, 3600):
        return JsonResponse({'ok': False, 'message': 'Too many replies from this connection. Please try again later.'}, status=429)
    item = form.save(commit=False)
    item.review, item.parent_reply = review, parent
    item.is_review_author = is_review_author
    item.ip_address = client_ip(request)
    token = secrets.token_urlsafe(32)
    item.manage_token_hash = _manage_token_hash(token)
    item.save()
    return JsonResponse({
        'ok': True,
        'reply': _reply_json(item, request),
        'manage_token': token,
        'manage_url': f'{book.get_absolute_url()}#manage-reply-{item.pk}-{token}',
    }, status=201)


@require_POST
def manage_reply(request, slug, pk):
    book = get_object_or_404(_visible(request), slug=slug)
    item = get_object_or_404(ReviewReply, pk=pk, review__book=book)
    if not _owns_content(item, request.POST.get('manage_token', '')):
        return JsonResponse({'ok': False, 'message': 'This private reply link is invalid.'}, status=403)
    action = request.POST.get('action')
    if action == 'delete':
        item.delete()
        return JsonResponse({'ok': True, 'deleted': True})
    if action != 'edit':
        return JsonResponse({'ok': False, 'message': 'Choose edit or delete.'}, status=400)
    form = ReviewReplyForm(request.POST, instance=item)
    if not form.is_valid():
        return JsonResponse({'ok': False, 'errors': form.errors.get_json_data()}, status=400)
    form.save()
    return JsonResponse({'ok': True, 'reply': _reply_json(item, request)})


# ---------------------------------------------------------------- automatic payment approval
TXN_RE = re.compile(r'(?:TID|TRX\s*ID|TXN\s*ID|TRANSACTION\s*ID|REF(?:ERENCE)?(?:\s*NO)?)\s*[:#\-]?\s*([A-Z0-9]{6,20})', re.I)
AMOUNT_RE = re.compile(r'(?:RS\.?|PKR)\s*([0-9][0-9,]*(?:\.[0-9]+)?)', re.I)


def _approve(order, notice=None):
    order.status, order.approved_at, order.downloads_used = PurchaseRequest.APPROVED, timezone.now(), 0
    order.save(update_fields=['status', 'approved_at', 'downloads_used'])
    if notice:
        notice.matched = order
        notice.save(update_fields=['matched'])
    if order.email:
        send_mail(f'Your download is ready: {order.book.title}', f'Your payment was received. Download here: {request_absolute(order)}', None, [order.email], fail_silently=True)


def request_absolute(order):
    from django.conf import settings
    return settings.SITE_URL + order.get_absolute_url()


def _try_auto_approve(order):
    """The payment message may have reached the webhook before the buyer sent the receipt."""
    if not SiteSettings.load().payment_webhook_secret or not order.transaction_id:
        return
    notice = PaymentNotice.objects.filter(transaction_id__iexact=order.transaction_id.strip(), matched__isnull=True, amount__gte=order.amount).first()
    if notice:
        _approve(order, notice)


@csrf_exempt
@require_POST
def payment_webhook(request):
    """POST JSON {"transaction_id", "amount", "sender"} or {"message": "<SMS text>"}.
    Header X-Webhook-Secret must equal the secret in Site settings (or X-Signature = HMAC-SHA256 of the body)."""
    secret = SiteSettings.load().payment_webhook_secret
    if not secret:
        return JsonResponse({'ok': False, 'error': 'disabled'}, status=404)
    given = request.headers.get('X-Webhook-Secret', '')
    sig = request.headers.get('X-Signature', '')
    good_sig = hmac.new(secret.encode(), request.body, hashlib.sha256).hexdigest()
    if not (hmac.compare_digest(given, secret) or (sig and hmac.compare_digest(sig, good_sig))):
        return JsonResponse({'ok': False, 'error': 'forbidden'}, status=403)
    try:
        data = json.loads(request.body or b'{}')
    except ValueError:
        data = request.POST.dict()
    message = str(data.get('message') or '')[:1000]
    tid = str(data.get('transaction_id') or '').strip()
    if not tid and message:
        m = TXN_RE.search(message)
        tid = m.group(1) if m else ''
    try:
        amount = int(float(str(data.get('amount') or '0').replace(',', '')))
    except ValueError:
        amount = 0
    if not amount and message:
        m = AMOUNT_RE.search(message)
        amount = int(float(m.group(1).replace(',', ''))) if m else 0
    if not tid:
        return JsonResponse({'ok': False, 'error': 'no transaction id'}, status=400)
    notice, created = PaymentNotice.objects.get_or_create(transaction_id=tid[:60].upper(), defaults={'amount': amount, 'sender': str(data.get('sender') or '')[:80], 'raw': message})
    order = None
    if created:
        order = (PurchaseRequest.objects.filter(status=PurchaseRequest.PENDING, transaction_id__iexact=tid, amount__lte=amount)
                 .select_related('book').first())
        if order:
            _approve(order, notice)
    return JsonResponse({'ok': True, 'approved': bool(order)})
