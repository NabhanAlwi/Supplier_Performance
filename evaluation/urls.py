from django.urls import path
from . import views

app_name = "evaluation"
urlpatterns = [
    path("", views.DashboardView.as_view(), name="dashboard"),
    path("analisis/", views.RankingView.as_view(), name="analysis"),
    path("perbandingan/", views.RankingView.as_view(compare=True), name="compare"),
    path("rekomendasi/", views.RecommendationView.as_view(), name="recommendation"),
    path("hitung-ulang/", views.RecalculateView.as_view(), name="recalculate"),
]
