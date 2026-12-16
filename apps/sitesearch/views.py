from django.db.models import Q
from django.http import JsonResponse
from django.urls import reverse

from apps.blog.models import Post
from apps.books.models import Book
from apps.projects.models import Project
from apps.services.models import Service
from apps.skills.models import Skill
from core.ratelimit import too_many

PAGES = [('About', 'about:about', 'About me, story and education'), ('Contact', 'contact:contact', 'Send a message'),
         ('Book a call', 'booking:book', 'Pick a time for a call'), ('Project estimate', 'estimator:estimate', 'Price and timeline calculator'),
         ('API playground', 'playground:playground', 'Try the live API'), ('Experience', 'experience:experience', 'Work history'),
         ('Skills', 'skills:skills', 'Technologies'), ('Services', 'services:services', 'What I can build for you')]


def search(request):
    q = request.GET.get('q', '').strip()[:60]
    if len(q) < 2:
        return JsonResponse({'results': []})
    if too_many(request, 'search', 90, 60):
        return JsonResponse({'results': [], 'error': 'slow down'}, status=429)
    out = []
    for p in Project.objects.filter(published=True).filter(Q(title__icontains=q) | Q(summary__icontains=q) | Q(tags__name__icontains=q)).distinct()[:5]:
        out.append({'type': 'Project', 'title': p.short_title, 'url': p.get_absolute_url(), 'text': p.summary[:90]})
    for p in Post.objects.filter(published=True).filter(Q(title__icontains=q) | Q(excerpt__icontains=q) | Q(body__icontains=q))[:5]:
        out.append({'type': 'Article', 'title': p.title, 'url': p.get_absolute_url(), 'text': p.excerpt[:90]})
    for b in Book.objects.filter(published=True).filter(Q(title__icontains=q) | Q(subtitle__icontains=q) | Q(summary__icontains=q))[:4]:
        out.append({'type': 'Book', 'title': b.title, 'url': b.get_absolute_url(), 'text': (b.subtitle or b.summary)[:90]})
    for s in Service.objects.filter(Q(title__icontains=q) | Q(description__icontains=q))[:3]:
        out.append({'type': 'Service', 'title': s.title, 'url': reverse('services:services'), 'text': s.description[:90]})
    skills = list(Skill.objects.filter(name__icontains=q).values_list('name', flat=True)[:4])
    if skills:
        out.append({'type': 'Skill', 'title': ', '.join(skills), 'url': reverse('skills:skills'), 'text': ''})
    low = q.lower()
    for title, name, text in PAGES:
        if low in title.lower() or low in text.lower():
            out.append({'type': 'Page', 'title': title, 'url': reverse(name), 'text': text})
    return JsonResponse({'results': out[:16]})
