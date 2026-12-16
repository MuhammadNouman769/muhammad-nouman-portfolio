from datetime import date as date_cls

from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache

from apps.analytics.utils import client_ip
from apps.siteconfig.models import SiteSettings
from core.ratelimit import too_many

from . import slots
from .forms import BookingForm
from .ics import make_ics
from .models import Booking


def book(request):
    site = SiteSettings.load()
    if not site.booking_enabled:
        raise Http404('Booking is switched off.')
    form = BookingForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        start = form.cleaned_data['start']
        if too_many(request, 'booking', 4, 3600):
            form.add_error(None, 'Too many requests from this connection. Please try again in an hour.')
        elif not slots.is_open(start, site):
            form.add_error('start', 'That time was just taken or is not available. Pick another.')
        else:
            try:
                with transaction.atomic():
                    obj = form.save(commit=False)
                    obj.minutes, obj.ip_address = site.booking_slot_minutes, client_ip(request)
                    obj.save()
            except IntegrityError:
                form.add_error('start', 'That time was just taken. Pick another.')
            else:
                _notify(obj, site)
                return redirect(obj)
    days = slots.bookable_days(site)
    return render(request, 'booking/book.html', {'form': form, 'days': days, 'site_note': site.booking_note,
                                                  'minutes': site.booking_slot_minutes})


def slots_json(request):
    try:
        day = date_cls.fromisoformat(request.GET.get('date', ''))
    except ValueError:
        return JsonResponse({'slots': []}, status=400)
    if too_many(request, 'slots', 120, 60):
        return JsonResponse({'slots': []}, status=429)
    out = [{'value': timezone.localtime(s).strftime('%Y-%m-%dT%H:%M'), 'label': timezone.localtime(s).strftime('%I:%M %p').lstrip('0')}
           for s in slots.free_slots(day)]
    return JsonResponse({'slots': out})


@never_cache
def done(request, token):
    obj = get_object_or_404(Booking, token=token)
    resp = render(request, 'booking/done.html', {'b': obj})
    resp['X-Robots-Tag'] = 'noindex'
    return resp


def ics(request, token):
    obj = get_object_or_404(Booking, token=token)
    resp = HttpResponse(make_ics(obj, SiteSettings.load().owner_name), content_type='text/calendar; charset=utf-8')
    resp['Content-Disposition'] = 'attachment; filename="call.ics"'
    return resp


def _notify(b, site):
    when = timezone.localtime(b.start).strftime('%A %d %B, %I:%M %p')
    if site.email:
        send_mail(f'New call request: {b.name}', f'{b.name} ({b.email}, {b.phone or "no phone"}) asked for a call on {when}.\n\nTopic: {b.topic or "-"}\n\nConfirm it in the dashboard under Call bookings.',
                  None, [site.email], fail_silently=True)
    send_mail('Your call request', f'Hi {b.name}, I received your request for {when} (Pakistan time). I will confirm by email with a meeting link.',
              None, [b.email], fail_silently=True)
