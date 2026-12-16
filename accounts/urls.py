from django.urls import path
from . import views

app_name = "accounts"
urlpatterns = [
    path("", views.UserListView.as_view(), name="user_list"),
    path("baru/", views.UserCreateView.as_view(), name="user_create"),
    path("<int:pk>/ubah/", views.UserUpdateView.as_view(), name="user_update"),
]
