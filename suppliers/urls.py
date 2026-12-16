from django.urls import path
from . import views

app_name = "suppliers"
urlpatterns = [
    path("", views.SupplierListView.as_view(), name="list"),
    path("baru/", views.SupplierCreateView.as_view(), name="create"),
    path("<int:pk>/ubah/", views.SupplierUpdateView.as_view(), name="update"),
]
