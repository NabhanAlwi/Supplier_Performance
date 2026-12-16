from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView, DetailView, ListView
from accounts.models import Role
from core.permissions import RoleRequiredMixin
from evaluation.services import evaluate_period
from .domain import analyze_po
from .forms import GoodsReceiptForm, GoodsReceiptItemFormSet, ItemFormSet, PurchaseOrderForm
from .models import GoodsReceipt, GoodsReceiptItem, PurchaseOrder
from .services import refresh_status

S = PurchaseOrder.Status


class StaffOnly(RoleRequiredMixin):
    allowed_roles = (Role.STAFF,)


class POListView(StaffOnly, ListView):
    template_name = "procurement/po_list.html"
    paginate_by = 20

    def get_queryset(self):
        qs = PurchaseOrder.objects.select_related("supplier")
        st, q = self.request.GET.get("status", ""), self.request.GET.get("q", "").strip()
        if st in S.values:
            qs = qs.filter(status=st)
        if q:
            qs = qs.filter(Q(number__icontains=q) | Q(supplier__name__icontains=q))
        return qs

    def get_context_data(self, **kw):
        return super().get_context_data(statuses=S.choices, **kw)


class POCreateView(StaffOnly, CreateView):
    form_class = PurchaseOrderForm
    template_name = "procurement/po_form.html"

    def get_context_data(self, **kw):
        kw.setdefault("formset", ItemFormSet(self.request.POST or None))
        return super().get_context_data(**kw)

    def form_valid(self, form):
        formset = ItemFormSet(self.request.POST)
        if not formset.is_valid():
            return self.render_to_response(self.get_context_data(form=form, formset=formset))
        with transaction.atomic():
            po = form.save(commit=False)
            po.created_by = self.request.user
            po.save()
            formset.instance = po
            formset.save()
        messages.success(self.request, f"{po.number} tersimpan.")
        return redirect("procurement:po_detail", pk=po.pk)


class PODetailView(StaffOnly, DetailView):
    template_name = "procurement/po_detail.html"
    queryset = PurchaseOrder.objects.select_related("supplier", "created_by").with_receipts()

    def get_context_data(self, **kw):
        a = analyze_po(self.object)
        rows = [{"item": i, "received": a.received[i.pk], "good": a.good[i.pk]} for i in self.object.items.all()]
        return super().get_context_data(rows=rows, completed_on=a.completed_on, **kw)


class POCancelView(StaffOnly, View):
    def post(self, request, pk):
        po = get_object_or_404(PurchaseOrder, pk=pk)
        if po.receipts.exists():
            messages.error(request, "PO yang sudah memiliki penerimaan tidak dapat dibatalkan.")
        else:
            po.status = S.CANCELLED
            po.save(update_fields=["status"])
            messages.success(request, f"{po.number} dibatalkan.")
        return redirect("procurement:po_detail", pk=pk)


class GRListView(StaffOnly, ListView):
    template_name = "procurement/gr_list.html"
    paginate_by = 20
    queryset = GoodsReceipt.objects.select_related("po__supplier", "received_by")


class GRCreateView(StaffOnly, View):
    template_name = "procurement/gr_form.html"

    def _po(self, pk):
        return get_object_or_404(PurchaseOrder.objects.select_related("supplier").prefetch_related("items")
                                 .filter(status__in=[S.OPEN, S.PARTIAL]), pk=pk)  # BR-04

    @staticmethod
    def _initial(po):
        return [{"po_item_id": i.pk, "received_quantity": 0, "good_quantity": 0,
                 "label": f"{i.item_name} (dipesan {i.ordered_quantity:g} {i.unit})"} for i in po.items.all()]

    def get(self, request):
        pk = request.GET.get("po")
        if not pk:
            pos = PurchaseOrder.objects.filter(status__in=[S.OPEN, S.PARTIAL]).select_related("supplier")
            return render(request, self.template_name, {"open_pos": pos})
        po = self._po(pk)
        return render(request, self.template_name, {
            "po": po, "form": GoodsReceiptForm(po=po),
            "formset": GoodsReceiptItemFormSet(initial=self._initial(po))})

    def post(self, request):
        po = self._po(request.POST.get("po"))
        form = GoodsReceiptForm(request.POST, po=po)
        formset = GoodsReceiptItemFormSet(request.POST, initial=self._initial(po))
        ctx = {"po": po, "form": form, "formset": formset}
        if form.is_valid() and formset.is_valid():
            valid_ids = {i.pk for i in po.items.all()}
            rows = [f.cleaned_data for f in formset if f.cleaned_data["received_quantity"] > 0]
            ids = [r["po_item_id"] for r in rows]
            if not rows:
                form.add_error(None, "Isi minimal satu barang dengan jumlah diterima > 0.")
            elif not set(ids) <= valid_ids or len(ids) != len(set(ids)):
                form.add_error(None, "Data barang tidak sesuai dengan Purchase Order.")  # anti form tampering
            else:
                with transaction.atomic():
                    PurchaseOrder.objects.select_for_update().get(pk=po.pk)  # cegah race antar penerimaan
                    gr = GoodsReceipt.objects.create(po=po, received_by=request.user,
                                                     receipt_date=form.cleaned_data["receipt_date"])
                    GoodsReceiptItem.objects.bulk_create([GoodsReceiptItem(
                        receipt=gr, po_item_id=r["po_item_id"], received_quantity=r["received_quantity"],
                        good_quantity=r["good_quantity"], notes=r["notes"]) for r in rows])
                    refresh_status(po.pk)
                    evaluate_period(po.promised_date.strftime("%Y-%m"), supplier_ids=[po.supplier_id])
                messages.success(request, f"{gr.number} tersimpan; skor pemasok diperbarui.")
                return redirect("procurement:po_detail", pk=po.pk)
        return render(request, self.template_name, ctx, status=400 if form.errors or formset.errors else 200)
