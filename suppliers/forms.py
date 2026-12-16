from django import forms
from core.forms import BootstrapMixin
from .models import Supplier


class SupplierForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Supplier
        fields = ("name", "category", "contact", "address", "is_active")
        widgets = {"address": forms.Textarea(attrs={"rows": 3})}

    def clean_name(self):
        name = " ".join(self.cleaned_data["name"].split())
        qs = Supplier.objects.filter(name__iexact=name).exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Pemasok dengan nama ini sudah ada.")
        return name
