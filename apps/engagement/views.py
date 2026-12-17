from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404
from django.template.loader import render_to_string
from django.views.decorators.http import require_POST

from apps.blog.models import Post
from apps.books.models import Book, BookReview, ReviewReply
from apps.projects.models import Project
from core.ratelimit import too_many

from .identity import get_visitor_identity, set_visitor_cookie, visitor_hash
from .models import Comment, Reaction


def _published(queryset, request):
    return queryset if request.user.is_staff else queryset.filter(published=True)


def _target(request, target_type, pk):
    if target_type == 'post':
        return get_object_or_404(_published(Post.objects.all(), request), pk=pk)
    if target_type == 'project':
        return get_object_or_404(_published(Project.objects.all(), request), pk=pk)
    if target_type == 'book':
        return get_object_or_404(_published(Book.objects.all(), request), pk=pk)
    if target_type == 'book-review':
        return get_object_or_404(
            BookReview.objects.select_related('book').filter(
                approved=True, book__published=True), pk=pk)
    if target_type == 'book-reply':
        return get_object_or_404(
            ReviewReply.objects.select_related('review__book').filter(
                approved=True, review__approved=True, review__book__published=True), pk=pk)
    if target_type == 'comment':
        item = get_object_or_404(Comment.objects.filter(approved=True), pk=pk)
        target = item.content_object
        if not isinstance(target, (Post, Project)):
            raise Http404
        if not target.published and not request.user.is_staff:
            raise Http404
        return item
    raise Http404


def _json(request, data, status=200, identity=None, identity_is_new=False):
    response = JsonResponse(data, status=status)
    if identity is not None:
        set_visitor_cookie(response, request, identity, identity_is_new)
    return response


@require_POST
def like(request, target_type, pk):
    target = _target(request, target_type, pk)
    liked_value = request.POST.get('liked', '').lower()
    if liked_value not in ('true', 'false'):
        return JsonResponse({'ok': False, 'message': 'Choose whether to like or unlike this item.'}, status=400)
    if too_many(request, 'engagement-like', 60, 60):
        return JsonResponse(
            {'ok': False, 'message': 'Too many like updates. Please wait a minute and try again.'},
            status=429,
        )

    identity, is_new = get_visitor_identity(request)
    content_type = ContentType.objects.get_for_model(target, for_concrete_model=False)
    visitor = visitor_hash(identity)
    if liked_value == 'true':
        with transaction.atomic():
            Reaction.objects.get_or_create(
                content_type=content_type, object_id=target.pk, visitor_hash=visitor)
        liked = True
    else:
        Reaction.objects.filter(
            content_type=content_type, object_id=target.pk, visitor_hash=visitor).delete()
        liked = False

    count = Reaction.objects.filter(content_type=content_type, object_id=target.pk).count()
    return _json(request, {'ok': True, 'liked': liked, 'count': count}, identity=identity, identity_is_new=is_new)


@require_POST
def comment(request, target_type, pk):
    if target_type not in ('post', 'project'):
        raise Http404
    target = _target(request, target_type, pk)
    if request.POST.get('website', '').strip():
        return JsonResponse({'ok': False, 'message': 'Please try again.'}, status=400)
    name = request.POST.get('name', '').strip()
    text = request.POST.get('text', '').strip()
    parent_id = request.POST.get('parent', '').strip()
    errors = {}
    if not name or len(name) > 60:
        errors['name'] = 'Enter a name of 60 characters or fewer.'
    if not text or len(text) > 1000:
        errors['text'] = 'Enter a comment of 1,000 characters or fewer.'
    if errors:
        return JsonResponse({'ok': False, 'errors': errors}, status=400)
    if too_many(request, 'engagement-comment', 10, 3600):
        return JsonResponse(
            {'ok': False, 'message': 'You have posted several comments. Please try again later.'},
            status=429,
        )

    content_type = ContentType.objects.get_for_model(target, for_concrete_model=False)
    parent = None
    if parent_id:
        parent = get_object_or_404(
            Comment.objects.filter(
                content_type=content_type, object_id=target.pk, approved=True, parent__isnull=True),
            pk=parent_id,
        )

    item = Comment.objects.create(
        content_type=content_type,
        object_id=target.pk,
        parent=parent,
        name=name,
        text=text,
    )
    attach_reactions(request, [item])
    html = render_to_string(
        'engagement/_comment.html',
        {'comment': item, 'target_type': 'comment', 'is_reply': bool(parent)},
        request=request,
    )
    return _json(request, {
        'ok': True,
        'html': html,
        'parent_id': parent.pk if parent else None,
    }, status=201)


def comment_context(request, target):
    content_type = ContentType.objects.get_for_model(target, for_concrete_model=False)
    replies = Comment.objects.filter(approved=True, parent__isnull=False).order_by('created_at')
    comments = list(
        Comment.objects.filter(
            content_type=content_type, object_id=target.pk, approved=True, parent__isnull=True,
        ).prefetch_related(Prefetch('replies', queryset=replies))[:50]
    )
    visible = comments + [reply for item in comments for reply in item.replies.all()]
    attach_reactions(request, [target, *visible])
    return {
        'comments': comments,
        'comments_count': Comment.objects.filter(
            content_type=content_type, object_id=target.pk, approved=True).count(),
    }


def attach_reactions(request, objects):
    objects = list(objects)
    if not objects:
        return
    identity, _is_new = get_visitor_identity(request)
    visitor = visitor_hash(identity)
    content_types = {}
    object_ids_by_type = {}
    for obj in objects:
        ct = ContentType.objects.get_for_model(obj, for_concrete_model=False)
        content_types[obj] = ct.pk
        object_ids_by_type.setdefault(ct.pk, set()).add(obj.pk)
        obj.like_count = 0
        obj.liked_by_visitor = False
    conditions = Q()
    for ct_id, object_ids in object_ids_by_type.items():
        conditions |= Q(content_type_id=ct_id, object_id__in=object_ids)
    rows = (Reaction.objects.filter(conditions).values('content_type_id', 'object_id')
            .annotate(count=Count('pk')))
    counts = {(row['content_type_id'], row['object_id']): row['count'] for row in rows}
    liked_rows = Reaction.objects.filter(conditions, visitor_hash=visitor).values_list(
        'content_type_id', 'object_id')
    liked = set(liked_rows)
    for obj, ct_id in content_types.items():
        key = (ct_id, obj.pk)
        obj.like_count = counts.get(key, 0)
        obj.liked_by_visitor = key in liked
