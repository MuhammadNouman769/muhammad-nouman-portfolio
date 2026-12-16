import secrets
from datetime import timedelta

from django.db import models
from django.db.models import Q
from django.urls import reverse


def _token():
    return secrets.token_urlsafe(18)


class Booking(models.Model):
    PENDING, CONFIRMED, DONE, CANCELLED = 'pending', 'confirmed', 'done', 'cancelled'
    STATUSES = [(PENDING, 'Waiting for you'), (CONFIRMED, 'Confirmed'), (DONE, 'Done'), (CANCELLED, 'Cancelled')]

    name = models.CharField(max_length=80)
    email = models.EmailField()
    phone = models.CharField('WhatsApp / phone', max_length=25, blank=True)
    topic = models.CharField(max_length=140, blank=True, help_text='What the call is about.')
    start = models.DateTimeField(db_index=True)
    minutes = models.PositiveSmallIntegerField(default=30)
    status = models.CharField(max_length=10, choices=STATUSES, default=PENDING, db_index=True)
    meeting_link = models.URLField(blank=True, help_text='Google Meet / Zoom link. Shown to the visitor once you confirm.')
    token = models.CharField(max_length=30, unique=True, default=_token, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ['start']
        constraints = [models.UniqueConstraint(fields=['start'], condition=~Q(status='cancelled'), name='one_live_booking_per_slot')]

    def __str__(self):
        return f'{self.name}, {self.start:%d %b %H:%M}'

    @property
    def end(self):
        return self.start + timedelta(minutes=self.minutes)

    def get_absolute_url(self):
        return reverse('booking:done', args=[self.token])
