from django.contrib.auth.mixins import UserPassesTestMixin


class RoleRequiredMixin(UserPassesTestMixin):
    """BR-01: pengguna hanya boleh mengakses fitur sesuai perannya.
    Anonim -> redirect login; login tapi salah peran -> 403."""
    allowed_roles: tuple = ()

    def test_func(self):
        u = self.request.user
        return u.is_authenticated and u.is_active and u.role in self.allowed_roles
