from django.contrib import messages
from django.db.models import Q
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView
from accounts.models import Role
from core.permissions import RoleRequiredMixin
from .forms import SupplierForm
from .models import Supplier


class StaffOnly(RoleRequiredMixin):
    allowed_roles = (Role.STAFF,)


class SupplierListView(StaffOnly, ListView):
    model = Supplier
    template_name = "suppliers/supplier_list.html"
    paginate_by = 20

    def get_queryset(self):
        qs = super().get_queryset()
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(code__icontains=q) | Q(category__icontains=q))
        return qs


class SupplierCreateView(StaffOnly, CreateView):
    form_class = SupplierForm
    template_name = "form.html"
    success_url = reverse_lazy("suppliers:list")
    extra_context = {"title": "Tambah pemasok"}

    def form_valid(self, form):
        messages.success(self.request, "Pemasok disimpan.")
        return super().form_valid(form)


class SupplierUpdateView(StaffOnly, UpdateView):
    model = Supplier
    form_class = SupplierForm
    template_name = "form.html"
    success_url = reverse_lazy("suppliers:list")
    extra_context = {"title": "Ubah pemasok"}

    def form_valid(self, form):
        messages.success(self.request, "Pemasok diperbarui.")
        return super().form_valid(form)
