import re

from django import forms
from django.forms import inlineformset_factory

from apps.about.models import Education, Profile
from apps.blog.models import Category, Post
from apps.booking.models import Booking
from apps.books.models import Book, BookReview, BookVolume, PaymentNotice, ReviewReply
from apps.estimator.models import EstimateOption, EstimateRequest
from apps.testimonials.models import Testimonial
from apps.experience.models import Experience, ExperienceHighlight
from apps.engagement.models import Comment as EngagementComment
from apps.projects.models import Project, ProjectFeature, ProjectTag
from apps.services.models import Service
from apps.siteconfig.models import Banner, SiteSettings
from apps.skills.models import Skill, SkillCategory

MAX_UPLOAD = 5 * 1024 * 1024


class StyledMixin:
    """Gives every widget the dashboard CSS classes so templates stay free of per-field markup."""

    def _style(self):
        for f in self.fields.values():
            w = f.widget
            if isinstance(w, forms.CheckboxInput):
                w.attrs['class'] = 'switch'
            elif isinstance(w, (forms.FileInput, forms.ClearableFileInput)):
                w.attrs['class'] = 'file'
            elif isinstance(w, forms.Select):
                w.attrs['class'] = 'inp'
            elif isinstance(w, forms.HiddenInput):
                pass
            else:
                w.attrs['class'] = 'inp'


class DashModelForm(StyledMixin, forms.ModelForm):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._style()

    def _check_upload(self, name):
        f = self.cleaned_data.get(name)
        if f and hasattr(f, 'size') and f.size > MAX_UPLOAD:
            raise forms.ValidationError('File is larger than 5 MB. Compress it and try again.')
        return f


class ProjectForm(DashModelForm):
    class Meta:
        model = Project
        fields = ['title', 'slug', 'summary', 'body', 'role', 'year', 'status', 'github_url', 'live_url', 'demo_url', 'demo_note', 'architecture_image',
                  'image', 'card_title', 'card_description', 'card_badge', 'card_image', 'featured', 'published', 'case_study', 'kind', 'accent', 'client_type', 'duration', 'team',
                  'challenge', 'solution', 'results', 'metrics', 'architecture', 'lessons', 'order_in_showcase']
        widgets = {'summary': forms.Textarea(attrs={'rows': 4}), 'body': forms.Textarea(attrs={'rows': 8}),
                   'challenge': forms.Textarea(attrs={'rows': 7}), 'solution': forms.Textarea(attrs={'rows': 7}),
                   'results': forms.Textarea(attrs={'rows': 5}), 'metrics': forms.Textarea(attrs={'rows': 5}),
                   'architecture': forms.Textarea(attrs={'rows': 6}), 'lessons': forms.Textarea(attrs={'rows': 5}),
                   'accent': forms.TextInput(attrs={'type': 'color'})}

    clean_image = lambda self: self._check_upload('image')  # noqa: E731
    clean_architecture_image = lambda self: self._check_upload('architecture_image')  # noqa: E731
    clean_card_image = lambda self: self._check_upload('card_image')  # noqa: E731

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ('kind', 'accent', 'order_in_showcase'):
            self.fields[name].required = False

    def clean_kind(self):
        return self.cleaned_data.get('kind') or 'other'

    def clean_accent(self):
        import re
        v = (self.cleaned_data.get('accent') or '').strip()
        if not v:
            return '#3452e8'
        if not re.fullmatch(r'#[0-9a-fA-F]{6}', v):
            raise forms.ValidationError('Use a hex colour like #3452e8.')
        return v

    def clean_order_in_showcase(self):
        return self.cleaned_data.get('order_in_showcase') or 0


class ProfileForm(DashModelForm):
    class Meta:
        model = Profile
        fields = ['headline', 'bio_paragraph_1', 'bio_paragraph_2', 'bio_paragraph_3']
        widgets = {f'bio_paragraph_{i}': forms.Textarea(attrs={'rows': 5}) for i in (1, 2, 3)}


class SiteSettingsForm(DashModelForm):
    class Meta:
        model = SiteSettings
        exclude = ['updated_at']
        widgets = {'payment_details': forms.Textarea(attrs={'rows': 4}), 'hero_text': forms.Textarea(attrs={'rows': 4}), 'meta_description': forms.Textarea(attrs={'rows': 3})}


class EngagementCommentForm(DashModelForm):
    class Meta:
        model = EngagementComment
        fields = ['content_type', 'object_id', 'parent', 'name', 'text', 'approved']

    def clean(self):
        data = super().clean()
        content_type = data.get('content_type')
        object_id = data.get('object_id')
        parent = data.get('parent')
        model = content_type.model_class() if content_type else None
        if model not in (Post, Project):
            self.add_error('content_type', 'Choose a blog post or project.')
        elif object_id and not model.objects.filter(pk=object_id).exists():
            self.add_error('object_id', 'Choose an existing post or project.')
        if parent:
            if (parent.content_type_id != getattr(content_type, 'pk', None)
                    or parent.object_id != object_id or parent.parent_id):
                self.add_error('parent', 'Choose a top-level comment on the same content.')
        return data

    clean_portrait = lambda self: self._check_upload('portrait')  # noqa: E731
    clean_og_image = lambda self: self._check_upload('og_image')  # noqa: E731
    clean_resume = lambda self: self._check_upload('resume')  # noqa: E731
    clean_payment_qr = lambda self: self._check_upload('payment_qr')  # noqa: E731

    WEEKDAYS = [('0', 'Mon'), ('1', 'Tue'), ('2', 'Wed'), ('3', 'Thu'), ('4', 'Fri'), ('5', 'Sat'), ('6', 'Sun')]
    booking_weekdays = forms.MultipleChoiceField(label='Days you take calls', choices=WEEKDAYS, required=False,
                                                 widget=forms.CheckboxSelectMultiple(attrs={'class': 'checks'}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.initial['booking_weekdays'] = [str(d) for d in self.instance.weekday_list]

    def clean_booking_weekdays(self):
        return ','.join(sorted(self.cleaned_data.get('booking_weekdays') or []))

    def clean(self):
        data = super().clean()
        start, end = data.get('booking_start_hour'), data.get('booking_end_hour')
        if start is not None and end is not None and not (0 <= start <= 23 and 1 <= end <= 24 and end > start):
            self.add_error('booking_end_hour', 'The last call must end after the first one starts (hours 0-24).')
        if (data.get('booking_slot_minutes') or 30) < 10:
            self.add_error('booking_slot_minutes', 'At least 10 minutes.')
        return data


class SkillCategoryForm(DashModelForm):
    class Meta:
        model = SkillCategory
        fields = ['name']


class ExperienceForm(DashModelForm):
    class Meta:
        model = Experience
        fields = ['role', 'organization', 'date_range']


class ServiceForm(DashModelForm):
    class Meta:
        model = Service
        fields = ['title', 'description']


class BannerForm(DashModelForm):
    class Meta:
        model = Banner
        fields = ['placement', 'title', 'text', 'image', 'button_text', 'button_url', 'accent', 'active']
        widgets = {'accent': forms.TextInput(attrs={'type': 'color'})}

    clean_image = lambda self: self._check_upload('image')  # noqa: E731

    def clean_accent(self):
        v = (self.cleaned_data.get('accent') or '#3452e8').strip()
        if not re.fullmatch(r'#[0-9a-fA-F]{6}', v):
            raise forms.ValidationError('Use a hex colour like #3452e8.')
        return v

    def clean_button_url(self):
        v = (self.cleaned_data.get('button_url') or '').strip()
        if v and not (v.startswith('/') or v.startswith('https://') or v.startswith('http://')):
            raise forms.ValidationError('Start with / for a page on this site, or https:// for another site.')
        return v


class EducationForm(DashModelForm):
    class Meta:
        model = Education
        fields = ['degree', 'institution', 'date_range']


# ---- inline rows -------------------------------------------------
class RowForm(StyledMixin, forms.ModelForm):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._style()


def _fs(parent, child, fields, **kw):
    class _F(RowForm):
        class Meta:
            model = child
            fields = ()

    _F.Meta.fields = fields
    if 'order' in fields:
        _F.Meta.widgets = {'order': forms.HiddenInput()}
    return inlineformset_factory(parent, child, form=_F, fields=fields, extra=kw.pop('extra', 0), can_delete=True, **kw)


ProjectTagFormSet = _fs(Project, ProjectTag, ['name'])
ProjectFeatureFormSet = _fs(Project, ProjectFeature, ['text', 'order'])
SkillFormSet = _fs(SkillCategory, Skill, ['name', 'order'])
HighlightFormSet = _fs(Experience, ExperienceHighlight, ['text', 'order'])


class PostForm(DashModelForm):
    published_at = forms.DateTimeField(
        label='Publish date', input_formats=['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y-%m-%d'],
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'))

    class Meta:
        model = Post
        fields = ['title', 'slug', 'excerpt', 'body', 'category', 'tags', 'cover_image', 'cover_accent',
                  'meta_description', 'published_at', 'featured', 'published']
        widgets = {'excerpt': forms.Textarea(attrs={'rows': 3, 'maxlength': 220}),
                   'body': forms.Textarea(attrs={'rows': 22}),
                   'cover_accent': forms.TextInput(attrs={'type': 'color'})}

    clean_cover_image = lambda self: self._check_upload('cover_image')  # noqa: E731

    def clean_cover_accent(self):
        import re
        v = (self.cleaned_data.get('cover_accent') or '').strip()
        if not re.fullmatch(r'#[0-9a-fA-F]{6}', v):
            raise forms.ValidationError('Use a hex colour like #3452e8.')
        return v.lower()


class CategoryForm(DashModelForm):
    class Meta:
        model = Category
        fields = ['name', 'slug']


MAX_PDF = 50 * 1024 * 1024


class BookForm(DashModelForm):
    written_on = forms.DateField(
        label='Written on', input_formats=['%Y-%m-%d'],
        widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'))

    class Meta:
        model = Book
        fields = ['title', 'slug', 'subtitle', 'author', 'summary', 'description', 'purpose', 'audience', 'learn',
                  'language', 'pages', 'written_on', 'download_price', 'cover_image', 'cover_accent', 'pdf_file', 'first_volume_title',
                  'meta_description', 'featured', 'published']
        widgets = {'summary': forms.Textarea(attrs={'rows': 3, 'maxlength': 220}),
                   'description': forms.Textarea(attrs={'rows': 10}),
                   'purpose': forms.Textarea(attrs={'rows': 5}),
                   'audience': forms.Textarea(attrs={'rows': 5}),
                   'learn': forms.Textarea(attrs={'rows': 5}),
                   'cover_accent': forms.TextInput(attrs={'type': 'color'})}

    clean_cover_image = lambda self: self._check_upload('cover_image')  # noqa: E731

    def clean_cover_accent(self):
        v = (self.cleaned_data.get('cover_accent') or '').strip()
        if not re.fullmatch(r'#[0-9a-fA-F]{6}', v):
            raise forms.ValidationError('Use a hex colour like #1f7a5a.')
        return v.lower()

    def clean_pdf_file(self):
        return _validate_pdf(self.cleaned_data.get('pdf_file'))


def _validate_pdf(f):
    """Shared by the book form and the volume rows: .pdf name, <= MAX_PDF, real PDF header."""
    if f and hasattr(f, 'size') and hasattr(f, 'read') and not getattr(f, '_committed', False):
        if not f.name.lower().endswith('.pdf'):
            raise forms.ValidationError('Upload a .pdf file.')
        if f.size > MAX_PDF:
            raise forms.ValidationError('PDF is larger than 50 MB. Compress it and try again.')
        head = f.read(5)
        f.seek(0)
        if head != b'%PDF-':
            raise forms.ValidationError('This file is not a valid PDF.')
    return f


class BookVolumeForm(RowForm):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields['title'].label = 'Volume title'
        self.fields['pdf_file'].label = 'PDF file for this volume'
        self.fields['pages'].label = 'Pages'

    class Meta:
        model = BookVolume
        fields = ['title', 'pdf_file', 'pages', 'order']
        widgets = {'order': forms.HiddenInput(),
                   'title': forms.TextInput(attrs={'placeholder': 'Title, e.g. Volume 2: Advanced (optional)'}),
                   'pages': forms.NumberInput(attrs={'placeholder': 'Pages (optional)', 'min': 1})}

    def clean_pdf_file(self):
        return _validate_pdf(self.cleaned_data.get('pdf_file'))


BookVolumeFormSet = inlineformset_factory(Book, BookVolume, form=BookVolumeForm, fields=['title', 'pdf_file', 'pages', 'order'],
                                          extra=0, can_delete=True)


class TestimonialForm(DashModelForm):
    class Meta:
        model = Testimonial
        fields = ['name', 'role', 'company', 'quote', 'rating', 'photo', 'project', 'published']
        widgets = {'quote': forms.Textarea(attrs={'rows': 4})}

    clean_photo = lambda self: self._check_upload('photo')  # noqa: E731


class BookingDashForm(DashModelForm):
    class Meta:
        model = Booking
        fields = ['status', 'name', 'email', 'phone', 'topic', 'start', 'minutes', 'meeting_link']
        widgets = {'start': forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M')}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['start'].input_formats = ['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M']


class EstimateOptionForm(DashModelForm):
    class Meta:
        model = EstimateOption
        fields = ['kind', 'label', 'description', 'price', 'days', 'multiplier', 'active']


class EstimateRequestForm(DashModelForm):
    class Meta:
        model = EstimateRequest
        fields = ['handled', 'name', 'email', 'phone', 'note', 'summary', 'low', 'high', 'days']
        widgets = {'note': forms.Textarea(attrs={'rows': 3}), 'summary': forms.Textarea(attrs={'rows': 4})}


class BookReviewForm(DashModelForm):
    class Meta:
        model = BookReview
        fields = ['approved', 'book', 'name', 'rating', 'text', 'owner_reply']
        widgets = {'text': forms.Textarea(attrs={'rows': 4}),
                   'owner_reply': forms.Textarea(attrs={'rows': 4})}


class ReviewReplyDashForm(DashModelForm):
    class Meta:
        model = ReviewReply
        fields = ['approved', 'review', 'name', 'text']
        widgets = {'text': forms.Textarea(attrs={'rows': 4})}


class PaymentNoticeForm(DashModelForm):
    class Meta:
        model = PaymentNotice
        fields = ['transaction_id', 'amount', 'sender', 'raw']
        widgets = {'raw': forms.Textarea(attrs={'rows': 4})}
