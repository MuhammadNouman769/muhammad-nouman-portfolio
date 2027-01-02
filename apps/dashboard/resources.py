"""Registry that drives every content screen (list, add/edit, delete, reorder) in the dashboard."""
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Tuple

from django.utils import timezone

from apps.about.models import Education, Profile
from apps.blog.models import Category, Post
from apps.booking.models import Booking
from apps.books.models import Book, BookReview, PaymentNotice, ReviewReply
from apps.estimator.models import EstimateOption, EstimateRequest
from apps.testimonials.models import Testimonial
from apps.experience.models import Experience
from apps.engagement.models import Comment as EngagementComment
from apps.projects.models import Project
from apps.services.models import Service
from apps.siteconfig.models import Banner, SiteSettings
from apps.skills.models import SkillCategory

from . import forms as f


@dataclass
class Resource:
    key: str
    model: type
    form: type
    label: str            # singular, e.g. "Project"
    plural: str
    icon: str
    columns: List[Tuple[str, Callable]]
    fieldsets: List[Tuple[str, str, List[str]]] = field(default_factory=list)  # (title, help, fields)
    formsets: List[Tuple[str, type, str, str, bool]] = field(default_factory=list)  # (related_name, class, title, help, ordered)
    toggles: List[str] = field(default_factory=list)
    reorder: bool = True
    singleton: bool = False
    public_url: Optional[Callable] = None
    blurb: str = ''
    group: str = 'Content'

    def queryset(self):
        qs = self.model.objects.all()
        return qs


STATUS_PILL = {'live': 'ok', 'progress': 'warn', 'deployment': 'info'}

RESOURCES = {r.key: r for r in [
    Resource(
        key='projects', model=Project, form=f.ProjectForm, label='Project', plural='Projects', icon='layers',
        blurb='Everything shown on the Projects page and its detail pages. Drag rows to change the order visitors see.',
        columns=[('Project', lambda o: o.short_title), ('Status', lambda o: o.get_status_display()),
                 ('Stack', lambda o: ', '.join(t.name for t in o.tags.all()[:4]))],
        fieldsets=[
            ('Basics', 'This is what visitors and Google see first.', ['title', 'slug', 'summary', 'status']),
            ('Case study', 'Optional. Adds depth to the project page and helps search rankings.', ['role', 'year', 'body']),
            ('Links and cover', '', ['github_url', 'live_url', 'image']),
            ('Live demo and diagram', 'A "Try the demo" button and an architecture picture make the case study stronger.', ['demo_url', 'demo_note', 'architecture_image']),
            ('Card on the site', 'How this project looks as a card on the home page, Projects page and More work. Everything is optional: empty fields fall back to the project name, summary and cover.', ['card_title', 'card_description', 'card_badge', 'card_image']),
            ('Full case study', 'Tick "case study" to feature this project in the showcase with the sections below.',
             ['case_study', 'order_in_showcase', 'kind', 'accent', 'client_type', 'duration', 'team']),
            ('Story', 'Challenge, solution and lessons: a blank line starts a new paragraph.', ['challenge', 'solution', 'lessons']),
            ('Proof', 'Results: one per line. Metrics: one per line as value|label (e.g. 200+|automated tests). Architecture: one per line, in flow order, as Label|detail (e.g. Caddy|HTTPS and routing).',
             ['results', 'metrics', 'architecture']),
            ('Visibility', '', ['published', 'featured']),
        ],
        formsets=[
            ('tags', f.ProjectTagFormSet, 'Tech stack', 'Short tags shown on the card, like Django or Redis.', False),
            ('features', f.ProjectFeatureFormSet, 'Capabilities', 'What the project does. One line each.', True),
        ],
        toggles=['published', 'featured'],
        public_url=lambda o: o.get_absolute_url() if o.published else None,
    ),
    Resource(
        key='blog', model=Post, form=f.PostForm, label='Post', plural='Blog posts', icon='book',
        blurb='Articles shown on the Blog page. Newest first; write in Markdown. Untick Published to keep a draft (you can still preview it while signed in).',
        columns=[('Title', lambda o: o.title), ('Category', lambda o: o.category.name if o.category else ''),
                 ('Date', lambda o: f'{o.published_at:%d %b %Y}'), ('Read', lambda o: f'{o.read_minutes} min')],
        fieldsets=[
            ('Article', 'Title, a short summary for cards and Google, then the text.', ['title', 'slug', 'excerpt', 'body']),
            ('Organise', '', ['category', 'tags', 'published_at']),
            ('Cover and search', 'Without an image a cover is generated from the accent colour.', ['cover_image', 'cover_accent', 'meta_description']),
            ('Visibility', '', ['published', 'featured']),
        ],
        toggles=['published', 'featured'], reorder=False,
        public_url=lambda o: o.get_absolute_url() if o.published else None,
    ),
    Resource(
        key='blog-categories', model=Category, form=f.CategoryForm, label='Category', plural='Blog categories', icon='layers',
        blurb='Groups for blog posts. Drag to change the order of the filter chips.',
        columns=[('Category', lambda o: o.name), ('Posts', lambda o: f'{o.posts.count()} posts')],
        fieldsets=[('Category', '', ['name', 'slug'])],
    ),
    Resource(
        key='books', model=Book, form=f.BookForm, label='Book', plural='Books', icon='book',
        blurb='PDF books shown on the Books page. Upload the PDF and cover, write the purpose and who it helps. Newest first; featured books come first.',
        columns=[('Book', lambda o: o.title), ('Written', lambda o: o.written_on.strftime('%d %b %Y') if o.written_on else 'Not specified'),
                 ('Language', lambda o: o.get_language_display()),
                 ('PDF', lambda o: o.files_summary), ('Downloads', lambda o: str(o.download_count))],
        fieldsets=[
            ('Book', 'Title and the small description shown on the card.', ['title', 'slug', 'subtitle', 'author', 'summary']),
            ('Details page', 'Shown when a visitor opens the book. Purpose and audience are listed as sections.', ['description', 'purpose', 'audience', 'learn']),
            ('Facts', '', ['language', 'pages', 'written_on', 'download_price']),
            ('Files', 'The PDF is what visitors download. If the book has several volumes, upload Volume 1 here and add the rest under "More volumes" below. Without a cover image one is generated.', ['pdf_file', 'first_volume_title', 'cover_image', 'cover_accent']),
            ('Search', '', ['meta_description']),
            ('Visibility', '', ['published', 'featured']),
        ],
        toggles=['published', 'featured'], reorder=False,
        formsets=[('volumes', f.BookVolumeFormSet, 'More volumes', 'Only for books with several volumes: add Volume 2, 3 ... here (the PDF above is Volume 1). One volume = visitors download straight from the list; more = they see a details page with every volume.', True)],
        public_url=lambda o: o.get_absolute_url() if o.published else None,
    ),
    Resource(
        key='skills', model=SkillCategory, form=f.SkillCategoryForm, label='Skill group', plural='Skills', icon='cpu',
        blurb='Group skills by theme. Drag groups to reorder them on the Skills page.',
        columns=[('Group', lambda o: o.name), ('Skills', lambda o: f'{o.skills.count()} items'),
                 ('Preview', lambda o: ', '.join(s.name for s in o.skills.all()[:5]))],
        fieldsets=[('Group', '', ['name'])],
        formsets=[('skills', f.SkillFormSet, 'Skills in this group', 'Add as many as you need.', True)],
    ),
    Resource(
        key='experience', model=Experience, form=f.ExperienceForm, label='Role', plural='Experience', icon='briefcase',
        blurb='Your work history, newest first. Highlights appear as bullet points under each role.',
        columns=[('Role', lambda o: o.role), ('Organisation', lambda o: o.organization), ('Dates', lambda o: o.date_range)],
        fieldsets=[('Role', '', ['role', 'organization', 'date_range'])],
        formsets=[('highlights', f.HighlightFormSet, 'Highlights', 'What you built or owned. One line each.', True)],
    ),
    Resource(
        key='services', model=Service, form=f.ServiceForm, label='Service', plural='Services', icon='grid',
        blurb='What clients can hire you for.',
        columns=[('Service', lambda o: o.title), ('Description', lambda o: o.description)],
        fieldsets=[('Service', '', ['title', 'description'])],
    ),
    Resource(
        key='testimonials', model=Testimonial, form=f.TestimonialForm, label='Testimonial', plural='Testimonials', icon='users',
        blurb='Kind words from clients, shown on the home page. Drag to change the order.',
        columns=[('Name', lambda o: o.name), ('From', lambda o: o.byline or '-'), ('Rating', lambda o: '★' * o.rating),
                 ('Shown', lambda o: 'Yes' if o.published else 'Hidden')],
        fieldsets=[('Person', '', ['name', 'role', 'company', 'photo']), ('What they said', '', ['quote', 'rating', 'project']), ('Visibility', '', ['published'])],
        toggles=['published'],
    ),
    Resource(
        key='estimate-options', model=EstimateOption, form=f.EstimateOptionForm, label='Estimate option', plural='Estimate options', icon='sliders',
        blurb='What visitors can pick in the project estimate. Add project types (with a starting price), extra features (price added) and delivery speeds (multiplier).',
        columns=[('Option', lambda o: o.label), ('Kind', lambda o: o.get_kind_display().split(' (')[0]),
                 ('Price', lambda o: str(o.price) if o.kind != 'speed' else f'x{o.multiplier}'), ('Days', lambda o: str(o.days)),
                 ('Shown', lambda o: 'Yes' if o.active else 'Hidden')],
        fieldsets=[('Option', 'Project type: one is chosen. Feature: any can be added. Speed: one is chosen (first one is the default).', ['kind', 'label', 'description']),
                   ('Numbers', 'Price and days add up. For a speed option use only the multiplier (1.00 normal, 1.25 rush).', ['price', 'days', 'multiplier']),
                   ('Visibility', '', ['active'])],
        toggles=['active'],
    ),
    Resource(
        key='bookings', model=Booking, form=f.BookingDashForm, label='Call booking', plural='Call bookings', icon='clock', group='Inbox',
        blurb='Calls visitors asked for. Set the status to Confirmed and add a meeting link: the visitor gets an email with it.',
        columns=[('When', lambda o: timezone.localtime(o.start).strftime('%a %d %b, %I:%M %p')), ('Who', lambda o: o.name), ('Topic', lambda o: o.topic or '-'),
                 ('Status', lambda o: o.get_status_display())],
        fieldsets=[('Call', '', ['status', 'start', 'minutes', 'meeting_link']), ('Visitor', '', ['name', 'email', 'phone', 'topic'])],
        reorder=False,
    ),
    Resource(
        key='estimates', model=EstimateRequest, form=f.EstimateRequestForm, label='Estimate request', plural='Estimate requests', icon='mail', group='Inbox',
        blurb='People who asked for a project estimate. Tick Replied once you have answered.',
        columns=[('Who', lambda o: o.name), ('Range', lambda o: f'{o.currency}{o.low} - {o.currency}{o.high}'), ('Days', lambda o: str(o.days)),
                 ('Email', lambda o: o.email), ('Replied', lambda o: 'Yes' if o.handled else 'No')],
        fieldsets=[('Status', '', ['handled']), ('Visitor', '', ['name', 'email', 'phone', 'note']), ('What they picked', '', ['summary', 'low', 'high', 'days'])],
        toggles=['handled'], reorder=False,
    ),
    Resource(
        key='engagement-comments', model=EngagementComment, form=f.EngagementCommentForm,
        label='Site comment', plural='Site comments', icon='message', group='Inbox',
        blurb='Comments and replies posted on projects and blog articles. Hide inappropriate comments or delete them.',
        columns=[('On', lambda o: str(o.content_object) if o.content_object else 'Deleted content'),
                 ('By', lambda o: o.name), ('Comment', lambda o: o.text[:90]),
                 ('Visible', lambda o: 'Yes' if o.approved else 'Hidden')],
        fieldsets=[('Visibility', 'Hide or show this comment on the public page.', ['approved'])],
        toggles=['approved'], reorder=False,
    ),
    Resource(
        key='book-reviews', model=BookReview, form=f.BookReviewForm, label='Book review', plural='Book reviews', icon='book', group='Inbox',
        blurb='New reviews appear on the site automatically. Edit a review to change its details or author reply; untick Approved to hide it.',
        columns=[('Book', lambda o: o.book.title), ('By', lambda o: o.name), ('Rating', lambda o: '★' * o.rating),
                 ('Review', lambda o: o.text[:60]), ('Reply', lambda o: o.owner_reply[:60] or '-'),
                 ('Approved', lambda o: 'Yes' if o.approved else 'Hidden')],
        fieldsets=[('Moderation', 'Reviews are published by default. Untick Approved to hide a review.', ['approved']),
                   ('Review', '', ['book', 'name', 'rating', 'text']),
                   ('Author reply', 'Leave this empty to remove your reply.', ['owner_reply'])],
        toggles=['approved'], reorder=False,
    ),
    Resource(
        key='book-review-replies', model=ReviewReply, form=f.ReviewReplyDashForm, label='Review reply', plural='Review replies', icon='book', group='Inbox',
        blurb='Visitor replies to book reviews. Edit or delete a reply, or untick Approved to hide it from the public page.',
        columns=[('Review', lambda o: o.review.text[:55] or f'{o.review.rating}/5 review by {o.review.name}'),
                 ('By', lambda o: o.name), ('Reply', lambda o: o.text[:70]),
                 ('Approved', lambda o: 'Yes' if o.approved else 'Hidden')],
        fieldsets=[('Visibility', 'Replies are published by default. Untick Approved to hide a reply.', ['approved']),
                   ('Reply', '', ['review', 'name', 'text'])],
        toggles=['approved'], reorder=False,
    ),
    Resource(
        key='payment-notices', model=PaymentNotice, form=f.PaymentNoticeForm, label='Payment notice', plural='Payment notices', icon='wallet', group='Inbox',
        blurb='Payment messages received by the automatic approval webhook. Matched ones approved an order.',
        columns=[('Transaction', lambda o: o.transaction_id), ('Amount', lambda o: f'Rs {o.amount}'), ('Sender', lambda o: o.sender or '-'),
                 ('Order', lambda o: str(o.matched) if o.matched else 'Not matched yet')],
        fieldsets=[('Notice', '', ['transaction_id', 'amount', 'sender', 'raw'])], reorder=False,
    ),
    Resource(
        key='banners', model=Banner, form=f.BannerForm, label='Banner', plural='Banners', icon='grid',
        blurb='Picture banners. "Home page" adds a moving slide to the home slider; any other page shows the picture in that page\'s banner. Drag to change the slide order.',
        columns=[('Page', lambda o: o.get_placement_display()), ('Headline', lambda o: o.title or '(no headline)'),
                 ('Shown', lambda o: 'Yes' if o.active else 'Hidden')],
        fieldsets=[
            ('Where it appears', 'Pick the page. Home slides rotate; other pages use the first active banner.', ['placement', 'active']),
            ('Picture', 'Wide pictures (16:10) look best.', ['image', 'accent']),
            ('Words (home slider)', 'Optional headline, short text and a button. Leave empty for a picture-only slide.', ['title', 'text', 'button_text', 'button_url']),
        ],
        toggles=['active'],
    ),
    Resource(
        key='education', model=Education, form=f.EducationForm, label='Education', plural='Education', icon='book',
        blurb='Shown at the bottom of the About page.',
        columns=[('Degree', lambda o: o.degree), ('Institution', lambda o: o.institution), ('Years', lambda o: o.date_range)],
        fieldsets=[('Education', '', ['degree', 'institution', 'date_range'])],
    ),
]}

SINGLETONS = {
    'profile': Resource(
        key='profile', model=Profile, form=f.ProfileForm, label='About text', plural='About text', icon='user',
        columns=[], singleton=True, reorder=False,
        blurb='The bio shown on the About page.',
        fieldsets=[('Bio', 'Three short paragraphs read better than one long one.', ['headline', 'bio_paragraph_1', 'bio_paragraph_2', 'bio_paragraph_3'])],
    ),
    'settings': Resource(
        key='settings', model=SiteSettings, form=f.SiteSettingsForm, label='Site settings', plural='Site settings', icon='sliders',
        columns=[], singleton=True, reorder=False,
        blurb='Name, hero text, contact details, social links and search settings. Changes go live immediately.',
        fieldsets=[
            ('Identity', '', ['owner_name', 'brand_short', 'role_title', 'company_name', 'company_role']),
            ('Home page hero', 'The first thing a visitor reads.', ['hero_heading', 'hero_text', 'available', 'availability_text', 'open_remote', 'open_onsite', 'open_contract', 'timezone_note', 'lamp_default_on']),
            ('Contact', 'Shown on the Contact page and in the footer.', ['email', 'phone', 'whatsapp', 'location']),
            ('Book payments', 'Shown when a visitor clicks Download on a book.', ['payment_method', 'payment_title', 'payment_number', 'payment_qr', 'payment_details']),
            ('Automatic payment approval', 'Optional. Set a secret and point your SMS forwarder or payment provider at /books/payments/webhook/ (send it in the X-Webhook-Secret header). Matching payments approve orders on their own.', ['payment_webhook_secret']),
            ('Home page extras', '', ['show_testimonials', 'show_github']),
            ('Call booking', 'Visitors pick a free time on the Book a call page. Times are Pakistan time.', ['booking_enabled', 'booking_weekdays', 'booking_start_hour', 'booking_end_hour', 'booking_slot_minutes', 'booking_notice_hours', 'booking_window_days', 'booking_note']),
            ('Project estimate', 'Prices and options are under Estimate options.', ['estimate_enabled', 'estimate_currency', 'estimate_note']),
            ('Social', '', ['github', 'linkedin', 'x_twitter']),
            ('Search and sharing', 'Controls the Google snippet and link previews.', ['meta_title', 'meta_description', 'keywords', 'google_site_verification', 'bing_site_verification']),
            ('Files', '', ['portrait', 'og_image', 'resume']),
        ],
    ),
}
