from django import forms
from django.core.mail import send_mail
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from apps.analytics.utils import client_ip
from apps.siteconfig.models import SiteSettings
from core.ratelimit import too_many

from . import logic
from .models import EstimateRequest


class ContactPart(forms.Form):
    name = forms.CharField(max_length=80)
    email = forms.EmailField()
    phone = forms.CharField(max_length=25, required=False)
    note = forms.CharField(max_length=1500, required=False)
    website = forms.CharField(required=False)


def estimate(request):
    site = SiteSettings.load()
    if not site.estimate_enabled:
        raise Http404('Estimates are switched off.')
    opts = logic.options()
    errors, data = {}, request.POST
    if request.method == 'POST':
        form = ContactPart(data)
        picked = logic.compute(data.get('type'), data.getlist('feature'), data.get('speed'))
        if picked is None:
            errors['type'] = True
        if form.is_valid() and picked and not form.cleaned_data['website']:
            if too_many(request, 'estimate', 5, 3600):
                errors['limit'] = True
            else:
                obj = EstimateRequest.objects.create(
                    name=form.cleaned_data['name'], email=form.cleaned_data['email'], phone=form.cleaned_data['phone'],
                    note=form.cleaned_data['note'], summary='\n'.join(picked['labels']), low=picked['low'], high=picked['high'],
                    days=picked['days'], currency=site.estimate_currency, ip_address=client_ip(request))
                _notify(obj, site)
                return redirect('estimator:done', obj.token)
        elif form.is_valid() and form.cleaned_data['website']:
            return redirect('estimator:estimate')
        errors.update({k: True for k in form.errors})
    else:
        form = ContactPart()
    return render(request, 'estimator/estimate.html', {'opts': opts, 'form': form, 'errors': errors, 'data': data, 'selected': set(data.getlist('feature'))})


@require_POST
def estimate_json(request):
    """Live total for the page. The saved request is always recomputed on the server."""
    r = logic.compute(request.POST.get('type'), request.POST.getlist('feature'), request.POST.get('speed'))
    if r is None:
        return JsonResponse({'ok': False}, status=400)
    return JsonResponse({'ok': True, 'low': r['low'], 'high': r['high'], 'days': r['days']})


@never_cache
def done(request, token):
    obj = get_object_or_404(EstimateRequest, token=token)
    resp = render(request, 'estimator/done.html', {'e': obj, 'items': obj.summary.splitlines()})
    resp['X-Robots-Tag'] = 'noindex'
    return resp


def _notify(e, site):
    if site.email:
        send_mail(f'New estimate request: {e.name} ({e.currency}{e.low}-{e.high})',
                  f'{e.name}, {e.email}, {e.phone or "no phone"}\n\n{e.summary}\n\nRange: {e.currency}{e.low} to {e.currency}{e.high}, about {e.days} working days.\n\n{e.note}',
                  None, [site.email], fail_silently=True)
