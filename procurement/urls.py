from django.urls import path
from . import views

app_name = "procurement"
urlpatterns = [
    path("pesanan/", views.POListView.as_view(), name="po_list"),
    path("pesanan/baru/", views.POCreateView.as_view(), name="po_create"),
    path("pesanan/<int:pk>/", views.PODetailView.as_view(), name="po_detail"),
    path("pesanan/<int:pk>/batal/", views.POCancelView.as_view(), name="po_cancel"),
    path("penerimaan/", views.GRListView.as_view(), name="gr_list"),
    path("penerimaan/baru/", views.GRCreateView.as_view(), name="gr_create"),
]
