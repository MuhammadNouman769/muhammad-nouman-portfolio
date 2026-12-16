from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.projects.models import Project
from apps.siteconfig.models import SiteSettings

from .models import Testimonial

User = get_user_model()


class TestimonialTests(TestCase):
    def setUp(self):
        self.p = Project.objects.create(title='Alpha Platform', summary='s', order=1)
        self.t = Testimonial.objects.create(name='Ayesha Khan', role='COO', company='Acme', quote='Brilliant work, delivered early.', rating=4, project=self.p)
        Testimonial.objects.create(name='Hidden Person', quote='Secret words.', published=False)

    def test_shown_on_home_with_project_link_and_stars(self):
        r = self.client.get('/')
        self.assertContains(r, 'Brilliant work, delivered early.')
        self.assertContains(r, 'COO, Acme')
        self.assertContains(r, self.p.get_absolute_url())
        self.assertContains(r, '<i class="on">★</i>', count=4)
        self.assertNotContains(r, 'Secret words.')

    def test_hidden_when_none_or_switched_off(self):
        s = SiteSettings.load()
        s.show_testimonials = False
        s.save()
        self.assertNotContains(self.client.get('/'), 'Brilliant work')
        s.show_testimonials = True
        s.save()
        Testimonial.objects.all().delete()
        self.assertNotContains(self.client.get('/'), 'Kind words')

    def test_dashboard_crud(self):
        User.objects.create_user('boss', 'b@example.com', 'pw12345!x', is_staff=True)
        self.client.login(username='boss', password='pw12345!x')
        self.assertContains(self.client.get('/dashboard/content/testimonials/'), 'Ayesha Khan')
        r = self.client.post('/dashboard/content/testimonials/new/', {'name': 'New One', 'role': '', 'company': '', 'quote': 'Great.', 'rating': 5, 'published': 'on'})
        self.assertEqual(r.status_code, 302)
        self.assertContains(self.client.get('/'), 'Great.')
        r = self.client.post('/dashboard/content/testimonials/new/', {'name': 'Bad', 'quote': 'x', 'rating': 9})
        self.assertEqual(r.status_code, 200)
        self.client.post(f'/dashboard/content/testimonials/{self.t.pk}/delete/')
        self.assertFalse(Testimonial.objects.filter(pk=self.t.pk).exists())
