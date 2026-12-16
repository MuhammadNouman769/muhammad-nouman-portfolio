import json

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt

from apps.blog.models import Post
from apps.books.models import Book
from apps.estimator import logic as est
from apps.projects.models import Project
from apps.services.models import Service
from apps.skills.models import SkillCategory
from core.ratelimit import too_many

ENDPOINTS = [
    {'method': 'GET', 'path': '/api/v1/projects/', 'about': 'All published projects.', 'params': [('status', 'live | progress | deployment'), ('q', 'search text')]},
    {'method': 'GET', 'path': '/api/v1/projects/{slug}/', 'about': 'One project with its stack and capabilities.', 'params': [], 'sample': {'slug': 'shiftboard'}},
    {'method': 'GET', 'path': '/api/v1/blog/', 'about': 'Latest articles.', 'params': [('limit', '1 to 20')]},
    {'method': 'GET', 'path': '/api/v1/books/', 'about': 'Published books with rating and price.', 'params': [('language', 'en | ur | roman')]},
    {'method': 'GET', 'path': '/api/v1/skills/', 'about': 'Skills grouped by category.', 'params': []},
    {'method': 'GET', 'path': '/api/v1/services/', 'about': 'What I can be hired for.', 'params': []},
    {'method': 'POST', 'path': '/api/v1/estimate/', 'about': 'Price range for a set of option ids (see GET /api/v1/estimate/options/).', 'params': [], 'body': '{"type": 1, "features": [], "speed": null}'},
    {'method': 'GET', 'path': '/api/v1/estimate/options/', 'about': 'Options you can send to the estimate endpoint.', 'params': []},
    {'method': 'GET', 'path': '/api/v1/health/', 'about': 'Service status.', 'params': []},
]


def _json(data, status=200):
    resp = JsonResponse(data, status=status, json_dumps_params={'indent': 2, 'ensure_ascii': False})
    resp['Cache-Control'] = 'no-store'
    resp['X-Robots-Tag'] = 'noindex'
    return resp


def _limited(request):
    return too_many(request, 'api', 60, 60)


def _project(p, full=False):
    d = {'slug': p.slug, 'title': p.title, 'summary': p.summary, 'status': p.status, 'year': p.year,
         'stack': [t.name for t in p.tags.all()], 'github': p.github_url or None, 'live': p.live_url or None,
         'demo': p.demo_url or None, 'url': settings.SITE_URL + p.get_absolute_url()}
    if full:
        d['capabilities'] = [f.text for f in p.features.all()]
        d['results'] = p.result_list
    return d


def projects(request):
    if _limited(request):
        return _json({'error': 'Rate limit: 60 requests per minute.'}, 429)
    qs = Project.objects.filter(published=True).prefetch_related('tags')
    if request.GET.get('status'):
        qs = qs.filter(status=request.GET['status'])
    if request.GET.get('q'):
        qs = qs.filter(title__icontains=request.GET['q'][:60])
    return _json({'count': qs.count(), 'results': [_project(p) for p in qs]})


def project_detail(request, slug):
    if _limited(request):
        return _json({'error': 'Rate limit: 60 requests per minute.'}, 429)
    try:
        p = Project.objects.prefetch_related('tags', 'features').get(published=True, slug=slug)
    except Project.DoesNotExist:
        return _json({'error': 'Project not found.'}, 404)
    return _json(_project(p, full=True))


def blog(request):
    if _limited(request):
        return _json({'error': 'Rate limit: 60 requests per minute.'}, 429)
    try:
        limit = max(1, min(20, int(request.GET.get('limit', 10))))
    except ValueError:
        limit = 10
    rows = Post.objects.filter(published=True).select_related('category')[:limit]
    return _json({'results': [{'slug': p.slug, 'title': p.title, 'excerpt': p.excerpt, 'category': p.category.name if p.category else None,
                               'published': p.published_at.date().isoformat(), 'read_minutes': p.read_minutes,
                               'url': settings.SITE_URL + p.get_absolute_url()} for p in rows]})


def books(request):
    if _limited(request):
        return _json({'error': 'Rate limit: 60 requests per minute.'}, 429)
    qs = Book.objects.filter(published=True).prefetch_related('reviews')
    if request.GET.get('language'):
        qs = qs.filter(language=request.GET['language'])
    return _json({'results': [{'slug': b.slug, 'title': b.title, 'author': b.author, 'language': b.language, 'pages': b.pages,
                               'download_price_pkr': b.download_price, 'rating': b.rating_avg or None, 'ratings': b.rating_count,
                               'url': settings.SITE_URL + b.get_absolute_url()} for b in qs]})


def skills(request):
    if _limited(request):
        return _json({'error': 'Rate limit: 60 requests per minute.'}, 429)
    return _json({'results': [{'category': c.name, 'skills': [s.name for s in c.skills.all()]} for c in SkillCategory.objects.prefetch_related('skills')]})


def services(request):
    if _limited(request):
        return _json({'error': 'Rate limit: 60 requests per minute.'}, 429)
    return _json({'results': [{'title': s.title, 'description': s.description} for s in Service.objects.all()]})


def estimate_options(request):
    if _limited(request):
        return _json({'error': 'Rate limit: 60 requests per minute.'}, 429)
    o = est.options()
    row = lambda x: {'id': x.pk, 'label': x.label, 'price': x.price, 'days': x.days}  # noqa: E731
    return _json({'types': [row(x) for x in o['types']], 'features': [row(x) for x in o['features']],
                  'speeds': [{'id': x.pk, 'label': x.label, 'multiplier': float(x.multiplier)} for x in o['speeds']]})


@csrf_exempt
def estimate(request):
    if request.method != 'POST':
        return _json({'error': 'Use POST with a JSON body.'}, 405)
    if _limited(request):
        return _json({'error': 'Rate limit: 60 requests per minute.'}, 429)
    try:
        body = json.loads(request.body or b'{}')
        r = est.compute(body.get('type'), body.get('features') or [], body.get('speed'))
    except (ValueError, TypeError, AttributeError):
        return _json({'error': 'Send JSON like {"type": 1, "features": [], "speed": null}.'}, 400)
    if r is None:
        return _json({'error': 'Unknown type or speed id. See /api/v1/estimate/options/.'}, 400)
    return _json({'low': r['low'], 'high': r['high'], 'working_days': r['days'], 'picked': r['labels']})


def health(request):
    return _json({'status': 'ok', 'projects': Project.objects.filter(published=True).count()})


def index(request):
    return _json({'name': 'Portfolio API', 'version': 1, 'docs': settings.SITE_URL + '/playground/',
                  'endpoints': [f"{e['method']} {e['path']}" for e in ENDPOINTS]})


def playground(request):
    sample = Project.objects.filter(published=True).values_list('slug', flat=True).first()
    eps = json.loads(json.dumps(ENDPOINTS))
    for e in eps:
        if 'sample' in e and sample:
            e['sample'] = {'slug': sample}
    return render(request, 'playground/playground.html', {'endpoints': eps, 'endpoints_json': json.dumps(eps)})
