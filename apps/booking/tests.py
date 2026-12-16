from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.siteconfig.models import SiteSettings

from . import slots
from .models import Booking

User = get_user_model()


def next_weekday(after_days=3, weekday_ok=True):
    d = timezone.localdate() + timedelta(days=after_days)
    while (d.weekday() < 5) != weekday_ok:
        d += timedelta(days=1)
    return d


def at(day, hour, minute=0):
    return slots._local(day, hour, minute)


class SlotTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_open_hours_on_a_working_day(self):
        day = next_weekday()
        free = slots.free_slots(day)
        self.assertEqual(timezone.localtime(free[0]).hour, 10)
        self.assertEqual(timezone.localtime(free[-1]).strftime('%H:%M'), '17:30')
        self.assertEqual(len(free), 16)

    def test_weekend_and_far_future_are_closed(self):
        self.assertEqual(slots.free_slots(next_weekday(3, weekday_ok=False)), [])
        self.assertEqual(slots.free_slots(timezone.localdate() + timedelta(days=60)), [])

    def test_notice_period_hides_soon_slots(self):
        s = SiteSettings.load()
        s.booking_notice_hours = 24 * 5
        s.save()
        day = timezone.localdate() + timedelta(days=1)
        self.assertEqual(slots.free_slots(day), [])

    def test_changed_days_and_hours_apply(self):
        s = SiteSettings.load()
        s.booking_weekdays, s.booking_start_hour, s.booking_end_hour, s.booking_slot_minutes = '5', 12, 14, 60
        s.save()
        sat = next_weekday(3, weekday_ok=False)
        while sat.weekday() != 5:
            sat += timedelta(days=1)
        self.assertEqual([timezone.localtime(x).hour for x in slots.free_slots(sat)], [12, 13])

    def test_booked_slot_disappears_but_cancelled_comes_back(self):
        day = next_weekday()
        start = at(day, 11)
        b = Booking.objects.create(name='A', email='a@example.com', start=start)
        self.assertNotIn(start, slots.free_slots(day))
        b.status = Booking.CANCELLED
        b.save()
        self.assertIn(start, slots.free_slots(day))

    def test_switched_off(self):
        s = SiteSettings.load()
        s.booking_enabled = False
        s.save()
        self.assertEqual(slots.free_slots(next_weekday()), [])
        self.assertEqual(self.client.get(reverse('booking:book')).status_code, 404)


class BookingFlowTests(TestCase):
    def setUp(self):
        cache.clear()
        self.day = next_weekday()
        self.when = at(self.day, 14).strftime('%Y-%m-%dT%H:%M')

    def post(self, **kw):
        data = {'name': 'Sara', 'email': 'sara@example.com', 'phone': '0300 1234567', 'topic': 'API', 'start': self.when}
        data.update(kw)
        return self.client.post(reverse('booking:book'), data)

    def test_page_and_slot_json(self):
        r = self.client.get(reverse('booking:book'))
        self.assertContains(r, 'Pick a time that suits you')
        self.assertContains(r, f'data-date="{self.day.isoformat()}"')
        j = self.client.get(reverse('booking:slots'), {'date': self.day.isoformat()}).json()
        self.assertIn(self.when, [s['value'] for s in j['slots']])
        self.assertEqual(self.client.get(reverse('booking:slots'), {'date': 'nope'}).status_code, 400)

    def test_booking_creates_pending_request_and_emails(self):
        s = SiteSettings.load()
        s.email = 'owner@example.com'
        s.save()
        r = self.post()
        b = Booking.objects.get()
        self.assertRedirects(r, b.get_absolute_url())
        self.assertEqual((b.status, b.minutes), ('pending', 30))
        self.assertEqual(sorted(m.to[0] for m in mail.outbox), ['owner@example.com', 'sara@example.com'])
        self.assertContains(self.client.get(b.get_absolute_url()), 'Request received')
        ics = self.client.get(reverse('booking:ics', args=[b.token]))
        self.assertIn('BEGIN:VEVENT', ics.content.decode())
        self.assertEqual(ics['Content-Type'].split(';')[0], 'text/calendar')

    def test_same_slot_cannot_be_booked_twice(self):
        self.post()
        r = self.post(name='Other', email='o@example.com')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'just taken')
        self.assertEqual(Booking.objects.count(), 1)

    def test_invalid_times_and_spam_are_rejected(self):
        self.assertEqual(self.post(start=at(self.day, 3).strftime('%Y-%m-%dT%H:%M')).status_code, 200)
        self.assertEqual(self.post(start=at(self.day, 14, 7).strftime('%Y-%m-%dT%H:%M')).status_code, 200)
        self.assertEqual(self.post(website='http://spam').status_code, 200)
        self.assertEqual(self.post(phone='abc').status_code, 200)
        self.assertEqual(Booking.objects.count(), 0)

    def test_rate_limit(self):
        for i in range(4):
            self.post(start=at(self.day, 10 + i).strftime('%Y-%m-%dT%H:%M'))
        r = self.post(start=at(self.day, 16).strftime('%Y-%m-%dT%H:%M'))
        self.assertContains(r, 'Too many requests')
        self.assertEqual(Booking.objects.count(), 4)


class BookingDashboardTests(TestCase):
    def setUp(self):
        cache.clear()
        User.objects.create_user('boss', 'b@example.com', 'pw12345!x', is_staff=True)
        self.client.login(username='boss', password='pw12345!x')
        self.b = Booking.objects.create(name='Sara', email='sara@example.com', start=at(next_weekday(), 11))

    def test_list_and_confirm_sends_email_with_link(self):
        self.assertContains(self.client.get('/dashboard/content/bookings/'), 'Sara')
        start = timezone.localtime(self.b.start).strftime('%Y-%m-%dT%H:%M')
        r = self.client.post(f'/dashboard/content/bookings/{self.b.pk}/', {
            'status': 'confirmed', 'name': 'Sara', 'email': 'sara@example.com', 'phone': '', 'topic': '', 'start': start,
            'minutes': 30, 'meeting_link': 'https://meet.example.com/abc'})
        self.assertEqual(r.status_code, 302)
        self.b.refresh_from_db()
        self.assertEqual(self.b.status, 'confirmed')
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('https://meet.example.com/abc', mail.outbox[0].body)
        self.assertContains(self.client.get(self.b.get_absolute_url()), 'https://meet.example.com/abc')

    def test_sidebar_badge_counts_waiting_calls(self):
        self.assertContains(self.client.get('/dashboard/'), 'Call bookings')
