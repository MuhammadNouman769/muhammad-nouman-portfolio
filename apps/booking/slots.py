from datetime import datetime, time, timedelta

from django.utils import timezone

from apps.siteconfig.models import SiteSettings

from .models import Booking


def _local(date, hour, minute=0):
    naive = datetime.combine(date, time(hour % 24, minute)) + timedelta(days=hour // 24)
    return timezone.make_aware(naive, timezone.get_current_timezone())


def bookable_days(site=None):
    """Dates a visitor may pick: allowed weekdays inside the booking window."""
    site = site or SiteSettings.load()
    today = timezone.localdate()
    days = site.weekday_list
    return [today + timedelta(days=i) for i in range(0, max(1, site.booking_window_days) + 1)
            if (today + timedelta(days=i)).weekday() in days]


def free_slots(date, site=None):
    """Start times still open on `date`, as aware datetimes."""
    site = site or SiteSettings.load()
    if not site.booking_enabled or date.weekday() not in site.weekday_list:
        return []
    length = max(10, site.booking_slot_minutes)
    earliest = timezone.now() + timedelta(hours=site.booking_notice_hours)
    latest_day = timezone.localdate() + timedelta(days=site.booking_window_days)
    if date > latest_day:
        return []
    day_start, day_end = _local(date, site.booking_start_hour), _local(date, site.booking_end_hour)
    taken = [(b.start, b.end) for b in Booking.objects.exclude(status=Booking.CANCELLED)
             .filter(start__lt=day_end, start__gte=day_start - timedelta(hours=6))]
    out, cur = [], day_start
    while cur + timedelta(minutes=length) <= day_end:
        end = cur + timedelta(minutes=length)
        if cur >= earliest and not any(cur < t_end and end > t_start for t_start, t_end in taken):
            out.append(cur)
        cur = end
    return out


def is_open(start, site=None):
    site = site or SiteSettings.load()
    return any(s == start for s in free_slots(timezone.localtime(start).date(), site))
