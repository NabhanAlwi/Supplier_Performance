import re
from django.contrib import messages
from django.db.models import Avg
from django.shortcuts import redirect
from django.utils import timezone
from django.views import View
from django.views.generic import TemplateView
from accounts.models import Role
from core.permissions import RoleRequiredMixin
from procurement.models import PurchaseOrder
from suppliers.models import Supplier
from .models import PerformanceScore
from .recommendation import RecommendationFactory
from .services import evaluate_period, rank_scores

PERIOD_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


class OwnerOnly(RoleRequiredMixin):
    allowed_roles = (Role.OWNER,)


class PeriodMixin(OwnerOnly):
    def get_period(self):
        p = self.request.GET.get("period") or self.request.POST.get("period", "")
        return p if PERIOD_RE.match(p) else timezone.localdate().strftime("%Y-%m")

    def ranked(self, supplier_ids=None):
        qs = PerformanceScore.objects.filter(assessment_period=self.get_period()).select_related("supplier")
        if supplier_ids:
            qs = qs.filter(supplier_id__in=supplier_ids)
        return rank_scores(list(qs))


class DashboardView(PeriodMixin, TemplateView):
    template_name = "evaluation/dashboard.html"

    def get_context_data(self, **kw):
        period, scores = self.get_period(), self.ranked()
        start_y, start_m = map(int, period.split("-"))
        return super().get_context_data(
            period=period, top=scores[:3], need_action=[s for s in scores if s.final_score is None or s.final_score < 70],
            active_suppliers=Supplier.objects.filter(is_active=True).count(),
            po_count=PurchaseOrder.objects.filter(order_date__year=start_y, order_date__month=start_m).count(),
            avg_score=PerformanceScore.objects.filter(assessment_period=period).aggregate(a=Avg("final_score"))["a"], **kw)


class RankingView(PeriodMixin, TemplateView):
    """Analisis (semua pemasok) atau Perbandingan (subset via ?s=)."""
    template_name = "evaluation/ranking.html"
    compare = False

    def get_context_data(self, **kw):
        ids = [int(x) for x in self.request.GET.getlist("s") if x.isdigit()] if self.compare else None
        return super().get_context_data(period=self.get_period(), scores=self.ranked(ids), compare=self.compare,
                                        all_suppliers=Supplier.objects.filter(is_active=True), selected=ids or [], **kw)


class RecommendationView(PeriodMixin, TemplateView):
    template_name = "evaluation/recommendation.html"

    def get_context_data(self, **kw):
        scores = self.ranked()
        for s in scores:
            s.rec = RecommendationFactory.create(s.final_score).generate(s)
        return super().get_context_data(period=self.get_period(), scores=scores, **kw)


class RecalculateView(OwnerOnly, View):
    def post(self, request):
        period = request.POST.get("period", "")
        if not PERIOD_RE.match(period):
            messages.error(request, "Periode tidak valid.")
            return redirect("evaluation:analysis")
        n = evaluate_period(period)
        messages.success(request, f"Skor {n} pemasok periode {period} dihitung ulang.")
        return redirect(f"{request.POST.get('next') or '/evaluasi/analisis/'}?period={period}"
                        if (request.POST.get("next") or "").startswith("/evaluasi/") else f"/evaluasi/analisis/?period={period}")
