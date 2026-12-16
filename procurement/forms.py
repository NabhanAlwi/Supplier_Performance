from django import forms
from django.forms import BaseInlineFormSet, inlineformset_factory
from core.forms import BootstrapMixin, date_widget
from suppliers.models import Supplier
from .models import PurchaseOrder, PurchaseOrderItem


class PurchaseOrderForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = PurchaseOrder
        fields = ("supplier", "order_date", "promised_date")
        widgets = {"order_date": date_widget(), "promised_date": date_widget()}

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.fields["supplier"].queryset = Supplier.objects.filter(is_active=True)

    def clean(self):
        d = super().clean()
        if d.get("order_date") and d.get("promised_date") and d["promised_date"] < d["order_date"]:
            self.add_error("promised_date", "Tanggal dijanjikan tidak boleh sebelum tanggal pesan.")
        return d


class ItemForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = PurchaseOrderItem
        fields = ("item_name", "unit", "ordered_quantity")


class BaseItemFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        names = [f.cleaned_data["item_name"].strip().lower() for f in self.forms
                 if f.cleaned_data and not f.cleaned_data.get("DELETE")]
        if len(names) != len(set(names)):
            raise forms.ValidationError("Nama barang dalam satu pesanan tidak boleh duplikat.")  # BR-03


ItemFormSet = inlineformset_factory(PurchaseOrder, PurchaseOrderItem, form=ItemForm, formset=BaseItemFormSet,
                                    extra=2, min_num=1, validate_min=True, can_delete=False)


class GoodsReceiptForm(BootstrapMixin, forms.Form):
    receipt_date = forms.DateField(label="Tanggal terima", widget=date_widget())

    def __init__(self, *a, po=None, **k):
        super().__init__(*a, **k)
        self.po = po

    def clean_receipt_date(self):
        d = self.cleaned_data["receipt_date"]
        if self.po and d < self.po.order_date:
            raise forms.ValidationError("Tanggal terima tidak boleh sebelum tanggal pemesanan.")
        return d


class GoodsReceiptItemForm(BootstrapMixin, forms.Form):
    po_item_id = forms.IntegerField(widget=forms.HiddenInput)
    received_quantity = forms.DecimalField(label="Diterima", min_value=0, max_digits=12, decimal_places=2)
    good_quantity = forms.DecimalField(label="Kondisi baik", min_value=0, max_digits=12, decimal_places=2)
    notes = forms.CharField(label="Catatan", max_length=255, required=False)

    def clean(self):
        d = super().clean()
        r, g = d.get("received_quantity"), d.get("good_quantity")
        if r is not None and g is not None and g > r:
            self.add_error("good_quantity", "Jumlah baik tidak boleh melebihi jumlah diterima.")  # ERD 3.4.4
        return d


GoodsReceiptItemFormSet = forms.formset_factory(GoodsReceiptItemForm, extra=0)
