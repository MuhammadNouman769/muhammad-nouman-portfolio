from django.conf import settings
from django.core.cache import cache
from django.core.validators import FileExtensionValidator
from django.db import models

CACHE_KEY = 'siteconfig:v1'


class SiteSettings(models.Model):
    """One row. Everything the visitor sees in the header, hero, footer and <head>."""

    # Identity
    owner_name = models.CharField(max_length=80, default='Muhammad Nouman')
    brand_short = models.CharField('Monogram', max_length=3, default='MN', help_text='Up to 3 letters shown in the logo.')
    role_title = models.CharField(max_length=80, default='Backend Engineer')
    company_name = models.CharField(max_length=80, blank=True, default='Xvera Labs')
    company_role = models.CharField(max_length=80, blank=True, default='Founder & CEO')

    # Hero
    hero_heading = models.CharField(max_length=140, default='Building the systems behind the storefront.')
    hero_text = models.TextField(
        default='I design and ship scalable Django and DRF backends: multi-vendor marketplaces, editorial '
                'platforms, and the APIs that hold them together.')
    available = models.BooleanField('Open for new projects', default=True)
    availability_text = models.CharField(max_length=80, default='Taking new projects')
    open_remote = models.BooleanField('Open to remote roles', default=True)
    open_onsite = models.BooleanField('Open to on-site roles', default=True)
    open_contract = models.BooleanField('Open to contract work', default=True)
    timezone_note = models.CharField(max_length=120, blank=True, default='PKT (UTC+5), flexible overlap with EU and US hours')
    lamp_default_on = models.BooleanField('Lamp starts switched on', default=False,
                                          help_text='Off: first-time visitors see a dark page and pull the lamp cord to reveal it. On: the page starts lit.')

    # Contact
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    whatsapp = models.CharField(max_length=40, blank=True, help_text='Digits with country code, e.g. 923001234567')
    location = models.CharField(max_length=120, blank=True)
    payment_method = models.CharField('Bank / wallet', max_length=60, blank=True, help_text='e.g. JazzCash, EasyPaisa, Meezan Bank')
    payment_title = models.CharField('Account title', max_length=80, blank=True)
    payment_number = models.CharField('Account number / IBAN', max_length=40, blank=True)
    payment_qr = models.ImageField('QR code', upload_to='payment/', blank=True, null=True, help_text='Screenshot of your account QR code. Max 5 MB.')
    payment_details = models.TextField('Message for buyers', blank=True, help_text='Shown above the account details. You can add a second account here.')
    github = models.URLField(blank=True)
    linkedin = models.URLField(blank=True)
    x_twitter = models.URLField('X / Twitter', blank=True)

    # SEO
    meta_title = models.CharField(max_length=70, blank=True, help_text='Home page title. Keep under 60 characters.')
    meta_description = models.CharField(max_length=170, blank=True, help_text='Shown in Google results. 120 to 160 characters works best.')
    keywords = models.CharField(max_length=250, blank=True, help_text='Comma separated. Optional.')
    google_site_verification = models.CharField(max_length=100, blank=True)
    bing_site_verification = models.CharField(max_length=100, blank=True)

    # Book payments (automatic approval)
    payment_webhook_secret = models.CharField('Automatic approval secret', max_length=64, blank=True,
                                              help_text='Leave empty to approve every receipt yourself. Set a long random word to let a payment notification (webhook) approve matching orders automatically.')

    # Home page extras
    show_github = models.BooleanField('Show GitHub activity on the home page', default=True)
    show_testimonials = models.BooleanField('Show client testimonials on the home page', default=True)

    # Booking
    booking_enabled = models.BooleanField('Visitors can book a call', default=True)
    booking_weekdays = models.CharField('Days you take calls', max_length=20, default='0,1,2,3,4')
    booking_start_hour = models.PositiveSmallIntegerField('First call starts at (hour, 0-23)', default=10)
    booking_end_hour = models.PositiveSmallIntegerField('Last call ends by (hour, 1-24)', default=18)
    booking_slot_minutes = models.PositiveSmallIntegerField('Call length (minutes)', default=30)
    booking_notice_hours = models.PositiveSmallIntegerField('Minimum notice (hours)', default=12)
    booking_window_days = models.PositiveSmallIntegerField('How many days ahead visitors can book', default=21)
    booking_note = models.CharField('Note shown on the booking page', max_length=200, blank=True,
                                    default='Times are in Pakistan time (PKT). I confirm by email with a meeting link.')

    # Project estimate
    estimate_enabled = models.BooleanField('Visitors can get a project estimate', default=True)
    estimate_currency = models.CharField('Currency symbol', max_length=8, default='$')
    estimate_note = models.CharField('Note under the estimate', max_length=220, blank=True,
                                     default='A rough range, not a quote. I confirm the final price after a short call.')

    # Files
    portrait = models.ImageField(upload_to='site/', blank=True, null=True,
                                 help_text='Transparent PNG/WebP cut-out works best. Leave empty to use the built-in portrait.')
    og_image = models.ImageField('Social share image', upload_to='site/', blank=True, null=True,
                                 help_text='1200x630. Used when the site is shared on WhatsApp, LinkedIn, X.')
    resume = models.FileField(upload_to='site/', blank=True, null=True,
                              validators=[FileExtensionValidator(['pdf'])])

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Site settings'
        verbose_name_plural = 'Site settings'

    def __str__(self):
        return 'Site settings'

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)
        cache.delete(CACHE_KEY)

    @classmethod
    def load(cls):
        obj = cache.get(CACHE_KEY)
        if obj is None:
            obj, _ = cls.objects.get_or_create(pk=1, defaults=dict(
                owner_name=settings.OWNER_NAME,
                email=settings.OWNER_EMAIL,
                phone=settings.OWNER_PHONE,
                location=settings.OWNER_LOCATION,
                github=settings.OWNER_GITHUB,
                linkedin=settings.OWNER_LINKEDIN,
                meta_title=f'{settings.OWNER_NAME} | Backend Engineer, Django and DRF',
                meta_description=('Backend engineer building scalable Django and DRF platforms: marketplaces, POS systems, '
                                  'editorial platforms and APIs. Founder of Xvera Labs.'),
            ))
            cache.set(CACHE_KEY, obj, 60)
        return obj

    @property
    def whatsapp_url(self):
        digits = ''.join(ch for ch in (self.whatsapp or self.phone) if ch.isdigit())
        return f'https://wa.me/{digits}' if digits else ''

    @property
    def github_username(self):
        from urllib.parse import urlparse
        parts = [p for p in urlparse(self.github or '').path.split('/') if p]
        return parts[0] if parts else ''

    @property
    def weekday_list(self):
        return [int(x) for x in self.booking_weekdays.split(',') if x.strip().isdigit() and 0 <= int(x) <= 6]

    @property
    def sameas(self):
        return [u for u in (self.github, self.linkedin, self.x_twitter) if u]


class Banner(models.Model):
    """A picture banner managed from the dashboard.

    Placement "home" adds a moving slide to the home page slider. Any other placement shows
    the image as the artwork of that page's banner (the first active one is used).
    """
    PLACEMENTS = [
        ('home', 'Home page (moving slider)'), ('about', 'About page'), ('projects', 'Projects page'),
        ('blog', 'Blog page'), ('books', 'Books page'), ('experience', 'Experience page'), ('skills', 'Skills page'),
        ('services', 'Services page'), ('contact', 'Contact page'), ('privacy', 'Privacy page'),
    ]
    placement = models.CharField(max_length=20, choices=PLACEMENTS, default='home')
    title = models.CharField(max_length=90, blank=True, help_text='Headline on a home slider slide. Also used as the image description.')
    text = models.CharField(max_length=200, blank=True, help_text='One or two short sentences under the headline (home slider only).')
    image = models.ImageField(upload_to='banners/', help_text='Wide picture, about 1600 x 1000 px (16:10). Max 5 MB.')
    button_text = models.CharField(max_length=30, blank=True, help_text='Optional, e.g. "Read case study".')
    button_url = models.CharField(max_length=300, blank=True, help_text='Optional page or link, e.g. /projects/btr-mall/ or https://...')
    accent = models.CharField(max_length=7, default='#3452e8', help_text='Hex colour for the glow behind this banner, e.g. #3452e8.')
    active = models.BooleanField(default=True, help_text='Untick to hide this banner without deleting it.')
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['placement', 'order', 'id']

    def __str__(self):
        return f'{self.get_placement_display()}: {self.title or self.image.name}'
