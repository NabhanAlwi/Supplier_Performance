from django.contrib.auth import views as auth_views
from django.urls import include, path

urlpatterns = [
    path("", include("core.urls")),
    path("login/", auth_views.LoginView.as_view(redirect_authenticated_user=True), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),  # POST-only (Django 5)
    path("pengguna/", include("accounts.urls")),
    path("pemasok/", include("suppliers.urls")),
    path("pengadaan/", include("procurement.urls")),
    path("evaluasi/", include("evaluation.urls")),
]
