from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView
from core.permissions import RoleRequiredMixin
from .forms import UserForm
from .models import Role, User


class AdminOnly(RoleRequiredMixin):
    allowed_roles = (Role.ADMIN,)


class UserListView(AdminOnly, ListView):
    model = User
    template_name = "accounts/user_list.html"
    ordering = ("first_name", "email")
    paginate_by = 20


class UserCreateView(AdminOnly, CreateView):
    form_class = UserForm
    template_name = "form.html"
    success_url = reverse_lazy("accounts:user_list")
    extra_context = {"title": "Tambah akun"}

    def form_valid(self, form):
        messages.success(self.request, "Akun berhasil ditambahkan.")
        return super().form_valid(form)


class UserUpdateView(AdminOnly, UpdateView):
    model = User
    form_class = UserForm
    template_name = "form.html"
    success_url = reverse_lazy("accounts:user_list")
    extra_context = {"title": "Ubah akun"}

    def form_valid(self, form):
        me = self.request.user
        if self.object.pk == me.pk and (not form.cleaned_data["is_active"] or form.cleaned_data["role"] != Role.ADMIN):
            form.add_error(None, "Anda tidak dapat menonaktifkan atau menurunkan peran akun Anda sendiri.")
            return self.form_invalid(form)
        messages.success(self.request, "Akun berhasil diperbarui.")
        return super().form_valid(form)
