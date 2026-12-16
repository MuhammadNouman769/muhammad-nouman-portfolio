import re

from django import forms

from .models import Booking


class BookingForm(forms.ModelForm):
    website = forms.CharField(required=False)  # honeypot
    start = forms.DateTimeField(input_formats=['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M'])

    class Meta:
        model = Booking
        fields = ['name', 'email', 'phone', 'topic', 'start']

    def clean_phone(self):
        v = self.cleaned_data['phone'].strip()
        if v and not re.fullmatch(r'\+?[0-9 \-]{10,18}', v):
            raise forms.ValidationError('Enter a valid number, e.g. 0300 1234567.')
        return v

    def clean_website(self):
        if self.cleaned_data.get('website'):
            raise forms.ValidationError('Spam detected.')
        return ''
