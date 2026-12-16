import secrets
from decimal import Decimal

from django.db import models


class EstimateOption(models.Model):
    TYPE, FEATURE, SPEED = 'type', 'feature', 'speed'
    KINDS = [(TYPE, 'Project type (pick one)'), (FEATURE, 'Extra feature (pick any)'), (SPEED, 'Delivery speed (pick one)')]

    kind = models.CharField(max_length=8, choices=KINDS, db_index=True)
    label = models.CharField(max_length=80)
    description = models.CharField(max_length=160, blank=True)
    price = models.PositiveIntegerField(default=0, help_text='In your currency. For a speed option leave 0.')
    days = models.PositiveIntegerField('Working days', default=0, help_text='Time this adds. For a speed option leave 0.')
    multiplier = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal('1.00'),
                                     help_text='Only for speed options: 1.00 = normal, 1.25 = rush (costs 25% more).')
    active = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['kind', 'order', 'id']

    def __str__(self):
        return f'{self.get_kind_display().split(" (")[0]}: {self.label}'


def _token():
    return secrets.token_urlsafe(16)


class EstimateRequest(models.Model):
    name = models.CharField(max_length=80)
    email = models.EmailField()
    phone = models.CharField(max_length=25, blank=True)
    note = models.TextField(blank=True)
    summary = models.TextField(help_text='What they picked.')
    low = models.PositiveIntegerField()
    high = models.PositiveIntegerField()
    days = models.PositiveIntegerField()
    currency = models.CharField(max_length=8, default='$')
    token = models.CharField(max_length=24, unique=True, default=_token, editable=False)
    handled = models.BooleanField('Replied', default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name}: {self.currency}{self.low}-{self.high}'
