"""Starting options so the estimate page works on day one. Edit them in the dashboard."""
from django.db import migrations

ROWS = [
    ('type', 'REST API backend', 'Django + DRF API for a mobile or web app', 1200, 15, 1),
    ('type', 'E-commerce / marketplace', 'Catalog, cart, orders, vendors, admin', 2500, 30, 2),
    ('type', 'Admin dashboard / CMS', 'Back office to manage your data and content', 1500, 18, 3),
    ('type', 'Custom business system', 'ERP, CRM, billing or workflow software', 3500, 45, 4),
    ('feature', 'Payments', 'Cards or local wallets, refunds, receipts', 400, 5, 1),
    ('feature', 'Login, roles and permissions', 'JWT or sessions, staff and customer roles', 300, 4, 2),
    ('feature', 'Email and WhatsApp notifications', 'Order, status and reminder messages', 250, 3, 3),
    ('feature', 'Background jobs and reports', 'Celery, scheduled tasks, PDF/Excel export', 350, 5, 4),
    ('feature', 'Docker deployment and CI', 'Server setup, HTTPS, automatic deploys', 300, 3, 5),
    ('speed', 'Normal delivery', 'Planned schedule', 0, 0, 1),
    ('speed', 'Rush delivery', 'Priority: about 25% faster, 25% more', 0, 0, 2),
]


def add(apps, schema_editor):
    Option = apps.get_model('estimator', 'EstimateOption')
    if Option.objects.exists():
        return
    for kind, label, desc, price, days, order in ROWS:
        Option.objects.create(kind=kind, label=label, description=desc, price=price, days=days, order=order,
                              multiplier='1.25' if label.startswith('Rush') else '1.00')


class Migration(migrations.Migration):
    dependencies = [('estimator', '0001_initial')]
    operations = [migrations.RunPython(add, migrations.RunPython.noop)]
