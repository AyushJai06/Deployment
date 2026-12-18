from django import forms
from django.core.validators import RegexValidator
from .models import UserProfile


phone_validator = RegexValidator(
    regex=r'^[0-9]{10,15}$',
    message='Enter a valid 10 to 15 digit mobile number.',
)
pincode_validator = RegexValidator(
    regex=r'^[0-9]{6}$',
    message='Enter a valid 6-digit PIN code.',
)


class ProfileUpdateForm(forms.ModelForm):
    email = forms.EmailField(required=False, max_length=254)
    phone = forms.CharField(
        required=False,
        max_length=15,
        validators=[phone_validator],
    )
    pincode = forms.CharField(
        required=False,
        max_length=10,
        validators=[pincode_validator],
    )

    class Meta:
        model = UserProfile
        fields = ['full_name', 'phone', 'address', 'city', 'state', 'pincode']
        widgets = {
            'address': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        if user is not None and not self.is_bound:
            self.fields['email'].initial = user.email

    def clean_email(self):
        return (self.cleaned_data.get('email') or '').strip()

    def clean_full_name(self):
        return (self.cleaned_data.get('full_name') or '').strip()

    def clean_address(self):
        return (self.cleaned_data.get('address') or '').strip()

    def clean_city(self):
        return (self.cleaned_data.get('city') or '').strip()

    def clean_state(self):
        return (self.cleaned_data.get('state') or '').strip()

    def save(self, commit=True):
        profile = super().save(commit=False)
        if self.user is not None:
            new_email = self.cleaned_data.get('email', '')
            if new_email != self.user.email:
                self.user.email = new_email
                if commit:
                    self.user.save(update_fields=['email'])
        if commit:
            profile.save()
        return profile
