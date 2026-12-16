from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('books', '0007_bookreview_paymentnotice'),
    ]

    operations = [
        migrations.AlterField(
            model_name='bookreview',
            name='approved',
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name='bookreview',
            name='owner_reply',
            field=models.TextField(blank=True, default='', max_length=800),
            preserve_default=False,
        ),
    ]
