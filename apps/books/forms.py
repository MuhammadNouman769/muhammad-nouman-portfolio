import re

from django import forms

from .models import BookReview, PurchaseRequest, ReviewReply


class PurchaseForm(forms.ModelForm):
    website = forms.CharField(required=False)  # honeypot: people never see it

    class Meta:
        model = PurchaseRequest
        fields = ['name', 'phone', 'email', 'transaction_id', 'receipt']
        labels = {'name': 'Your name', 'email': 'Email (optional)', 'transaction_id': 'Transaction ID (optional)',
                  'receipt': 'Payment receipt (screenshot)'}
        widgets = {'receipt': forms.FileInput(attrs={'accept': 'image/*'})}

    def __init__(self, *args, require_txn=False, **kwargs):
        super().__init__(*args, **kwargs)
        if require_txn:
            self.fields['transaction_id'].required = True
            self.fields['transaction_id'].label = 'Transaction ID (from the payment message)'

    def clean_phone(self):
        value = self.cleaned_data['phone'].strip()
        if not re.fullmatch(r'\+?[0-9 \-]{10,18}', value):
            raise forms.ValidationError('Enter a valid number, e.g. 0300 1234567.')
        return value

    def clean_receipt(self):
        f = self.cleaned_data.get('receipt')
        if f and f.size > 5 * 1024 * 1024:
            raise forms.ValidationError('The image is larger than 5 MB.')
        return f

    def clean_website(self):
        if self.cleaned_data.get('website'):
            raise forms.ValidationError('Spam detected.')
        return ''


class ReviewForm(forms.ModelForm):
    website = forms.CharField(required=False)  # honeypot
    rating = forms.TypedChoiceField(choices=[(i, i) for i in range(5, 0, -1)], coerce=int)

    class Meta:
        model = BookReview
        fields = ['name', 'rating', 'text']
        labels = {'name': 'Your name', 'text': 'Your review (optional)'}
        widgets = {'text': forms.Textarea(attrs={'rows': 3})}

    def clean_website(self):
        if self.cleaned_data.get('website'):
            raise forms.ValidationError('Spam detected.')
        return ''


class ReviewReplyForm(forms.ModelForm):
    website = forms.CharField(required=False)

    class Meta:
        model = ReviewReply
        fields = ['name', 'text']
        labels = {'name': 'Your name', 'text': 'Your reply'}
        widgets = {'text': forms.Textarea(attrs={'rows': 2, 'maxlength': 800})}

    def clean_website(self):
        if self.cleaned_data.get('website'):
            raise forms.ValidationError('Spam detected.')
        return ''
