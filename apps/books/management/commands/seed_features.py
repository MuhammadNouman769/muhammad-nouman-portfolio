"""Sample testimonials, book reviews and a booking so the new sections can be seen. Remove with --remove."""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.booking.models import Booking
from apps.books.models import Book, BookReview
from apps.testimonials.models import Testimonial

TAG = '[sample] '
PEOPLE = [
    ('Ayesha Khan', 'Operations Lead', 'Sample Retail Co.', 'Delivered a multi-vendor store on schedule. The admin panel saved my team hours every week.', 5),
    ('Daniel Moore', 'Founder', 'Sample Studio', 'Clear communication, clean code and a deployment that just worked. Would hire again.', 5),
    ('Bilal Ahmed', 'CTO', 'Sample Logistics', 'Our API handles thousands of requests a day without a hiccup. Great documentation too.', 4),
]


class Command(BaseCommand):
    help = 'Create (or with --remove, delete) sample testimonials, reviews and one booking.'

    def add_arguments(self, parser):
        parser.add_argument('--remove', action='store_true')

    def handle(self, *a, **o):
        if o['remove']:
            n1 = Testimonial.objects.filter(company__startswith='Sample ').delete()[0]
            n2 = BookReview.objects.filter(text__startswith=TAG).delete()[0]
            n3 = Booking.objects.filter(topic__startswith=TAG).delete()[0]
            self.stdout.write(f'Removed {n1} testimonials, {n2} reviews, {n3} bookings.')
            return
        for i, (name, role, company, quote, rating) in enumerate(PEOPLE):
            Testimonial.objects.get_or_create(name=name, company=company, defaults={'role': role, 'quote': quote, 'rating': rating, 'order': i})
        for book in Book.objects.filter(published=True)[:3]:
            BookReview.objects.get_or_create(book=book, name='Sample Reader', text=TAG + 'Clear and easy to follow. Highly recommended.', defaults={'rating': 5, 'approved': True})
        start = (timezone.localtime() + timedelta(days=2)).replace(hour=11, minute=0, second=0, microsecond=0)
        Booking.objects.get_or_create(start=start, defaults={'name': 'Sample Visitor', 'email': 'visitor@example.com', 'topic': TAG + 'Intro call', 'minutes': 30})
        self.stdout.write('Sample testimonials, reviews and a booking are ready. Remove them with: python manage.py seed_features --remove')
