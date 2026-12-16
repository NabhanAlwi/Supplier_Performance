from django import forms
from django.contrib.auth.password_validation import validate_password
from core.forms import BootstrapMixin
from .models import User


class UserForm(BootstrapMixin, forms.ModelForm):
    password = forms.CharField(label="Password", widget=forms.PasswordInput(render_value=False),
                               required=False, help_text="Kosongkan saat edit jika tidak diganti.")

    class Meta:
        model = User
        fields = ("first_name", "email", "role", "is_active")
        labels = {"first_name": "Nama", "is_active": "Akun aktif"}

    def clean_first_name(self):
        v = self.cleaned_data["first_name"].strip()
        if not v:
            raise forms.ValidationError("Nama wajib diisi.")
        return v

    def clean_password(self):
        pw = self.cleaned_data.get("password")
        if not self.instance.pk and not pw:
            raise forms.ValidationError("Password wajib diisi untuk akun baru.")
        if pw:
            validate_password(pw, self.instance)
        return pw

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = user.email.lower()
        user.username = user.email
        if self.cleaned_data.get("password"):
            user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user
