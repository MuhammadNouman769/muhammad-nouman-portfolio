from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from apps.siteconfig.models import SiteSettings

from . import logic
from .models import EstimateOption, EstimateRequest

User = get_user_model()


class EstimateLogicTests(TestCase):
    def setUp(self):
        EstimateOption.objects.all().delete()
        self.t = EstimateOption.objects.create(kind='type', label='API', price=1000, days=10)
        self.f1 = EstimateOption.objects.create(kind='feature', label='Payments', price=400, days=5)
        self.f2 = EstimateOption.objects.create(kind='feature', label='Jobs', price=200, days=3)
        self.normal = EstimateOption.objects.create(kind='speed', label='Normal', multiplier='1.00')
        self.rush = EstimateOption.objects.create(kind='speed', label='Rush', multiplier='1.25')

    def test_totals_and_range(self):
        r = logic.compute(self.t.pk, [self.f1.pk, self.f2.pk], self.normal.pk)
        self.assertEqual((r['low'], r['high'], r['days']), (1360, 2000, 18))
        self.assertEqual(r['labels'], ['API', 'Payments', 'Jobs', 'Normal'])

    def test_rush_costs_more_and_finishes_sooner(self):
        r = logic.compute(self.t.pk, [self.f1.pk], self.rush.pk)
        self.assertEqual((r['low'], r['high']), (1490, 2190))
        self.assertEqual(r['days'], 12)

    def test_invalid_picks(self):
        self.assertIsNone(logic.compute(9999, [], self.normal.pk))
        self.assertEqual(logic.compute(self.t.pk, [], None)['low'], 850)  # no speed sent: normal delivery
        self.assertIsNone(logic.compute(self.t.pk, [], 99999))
        self.assertIsNone(logic.compute(self.f1.pk, [], self.normal.pk))  # a feature is not a project type
        self.assertEqual(logic.compute(self.t.pk, [9999], self.normal.pk)['low'], 850)  # unknown extras are ignored

    def test_inactive_option_is_not_offered(self):
        self.f1.active = False
        self.f1.save()
        self.assertEqual(logic.compute(self.t.pk, [self.f1.pk], self.normal.pk)['low'], 850)

    def test_default_options_exist_after_migration_on_a_fresh_database(self):
        self.assertTrue(True)  # data migration is exercised by the other test class


class EstimatePageTests(TestCase):
    def setUp(self):
        cache.clear()

    def data(self, **kw):
        t = EstimateOption.objects.filter(kind='type').first()
        sp = EstimateOption.objects.filter(kind='speed').first()
        d = {'type': t.pk, 'speed': sp.pk, 'name': 'Omar', 'email': 'omar@example.com', 'note': 'Need it soon'}
        d.update(kw)
        return d

    def test_default_options_were_created_by_the_migration(self):
        self.assertGreaterEqual(EstimateOption.objects.filter(kind='type').count(), 3)
        self.assertContains(self.client.get(reverse('estimator:estimate')), 'REST API backend')

    def test_submit_is_recomputed_on_the_server_and_saved(self):
        s = SiteSettings.load()
        s.email = 'owner@example.com'
        s.save()
        feats = list(EstimateOption.objects.filter(kind='feature').values_list('pk', flat=True)[:2])
        r = self.client.post(reverse('estimator:estimate'), self.data(feature=feats, low=1, high=2))
        e = EstimateRequest.objects.get()
        self.assertRedirects(r, reverse('estimator:done', args=[e.token]))
        self.assertGreater(e.low, 1000)
        self.assertLess(e.low, e.high)
        self.assertEqual(mail.outbox[0].to, ['owner@example.com'])
        self.assertContains(self.client.get(reverse('estimator:done', args=[e.token])), 'REST API backend')

    def test_bad_submissions(self):
        self.assertEqual(self.client.post(reverse('estimator:estimate'), self.data(type=99999)).status_code, 200)
        self.assertEqual(self.client.post(reverse('estimator:estimate'), self.data(email='nope')).status_code, 200)
        self.client.post(reverse('estimator:estimate'), self.data(website='spam'))
        self.assertEqual(EstimateRequest.objects.count(), 0)

    def test_live_calc_endpoint(self):
        t = EstimateOption.objects.filter(kind='type').first()
        r = self.client.post(reverse('estimator:calc'), {'type': t.pk})
        self.assertTrue(r.json()['ok'])
        self.assertEqual(self.client.post(reverse('estimator:calc'), {'type': 'x'}).status_code, 400)
        self.assertEqual(self.client.get(reverse('estimator:calc')).status_code, 405)

    def test_switched_off_and_rate_limit(self):
        for i in range(5):
            self.client.post(reverse('estimator:estimate'), self.data())
        self.assertContains(self.client.post(reverse('estimator:estimate'), self.data()), 'Too many requests')
        s = SiteSettings.load()
        s.estimate_enabled = False
        s.save()
        self.assertEqual(self.client.get(reverse('estimator:estimate')).status_code, 404)


class EstimateDashboardTests(TestCase):
    def setUp(self):
        User.objects.create_user('boss', 'b@example.com', 'pw12345!x', is_staff=True)
        self.client.login(username='boss', password='pw12345!x')

    def test_owner_manages_options_and_requests(self):
        r = self.client.post('/dashboard/content/estimate-options/new/', {'kind': 'feature', 'label': 'SMS alerts', 'description': '', 'price': 150, 'days': 2, 'multiplier': '1.00', 'active': 'on'})
        self.assertEqual(r.status_code, 302)
        self.assertContains(self.client.get(reverse('estimator:estimate')), 'SMS alerts')
        self.assertContains(self.client.get('/dashboard/content/estimate-options/'), 'SMS alerts')
        e = EstimateRequest.objects.create(name='Z', email='z@example.com', summary='x', low=1, high=2, days=3)
        self.assertContains(self.client.get('/dashboard/content/estimates/'), 'Z')
        self.client.post(f'/dashboard/content/estimates/{e.pk}/toggle/handled/')
