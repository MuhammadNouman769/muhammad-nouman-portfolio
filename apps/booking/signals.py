from django.conf import settings
from django.core.mail import send_mail
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.utils import timezone

from .models import Booking


@receiver(pre_save, sender=Booking)
def remember_status(sender, instance, **kwargs):
    old = sender.objects.filter(pk=instance.pk).values_list('status', flat=True).first() if instance.pk else None
    instance._old_status = old


@receiver(post_save, sender=Booking)
def tell_visitor_when_confirmed(sender, instance, created, **kwargs):
    """Whoever confirms the call (dashboard or admin), the visitor gets the time and the meeting link."""
    if instance.status != Booking.CONFIRMED or getattr(instance, '_old_status', None) == Booking.CONFIRMED or not instance.email:
        return
    when = timezone.localtime(instance.start).strftime('%A %d %B, %I:%M %p')
    link = f'Meeting link: {instance.meeting_link}\n' if instance.meeting_link else ''
    send_mail('Your call is confirmed', f'Hi {instance.name}, your call is confirmed for {when} (Pakistan time).\n{link}'
              f'Details and calendar file: {settings.SITE_URL}{instance.get_absolute_url()}', None, [instance.email], fail_silently=True)
