import calendar
from collections import defaultdict
from datetime import date

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from procurement.domain import analyze_po
from procurement.models import PurchaseOrder
from suppliers.models import Supplier
from .kpi import KPIInput, calculate_all
from .models import PerformanceScore
from .recommendation import RecommendationFactory


def month_bounds(period: str) -> tuple[date, date]:
    y, m = map(int, period.split("-"))
    return date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])


def collect_inputs(period: str, as_of: date, supplier_ids=None) -> dict:
    """Bangun KPIInput semua pemasok dengan 3 query total. Total waktu O(P + I + R)."""
    start, end = month_bounds(period)
    pos = (PurchaseOrder.objects.filter(promised_date__range=(start, end))
           .exclude(status=PurchaseOrder.Status.CANCELLED).with_receipts())
    if supplier_ids:
        pos = pos.filter(supplier_id__in=supplier_ids)
    inputs = defaultdict(KPIInput)
    for po in pos:
        a = analyze_po(po)
        if a.completed_on:
            on_time = a.completed_on <= po.promised_date
        elif po.promised_date < as_of:
            on_time = False            # lewat jatuh tempo & belum selesai = terlambat (aturan #2)
        else:
            continue                   # belum jatuh tempo & belum selesai: belum dinilai (aturan #1)
        k = inputs[po.supplier_id]
        k.orders_evaluated += 1
        k.orders_on_time += on_time
        for item_id, ordered in a.ordered.items():
            received = a.received[item_id]
            k.quantity_pairs.append((ordered, received))   # over-delivery tetap dihukum (aturan #4)
            if received > 0:
                k.quality_pairs.append((received, a.good[item_id]))
    return inputs


@transaction.atomic
def evaluate_period(period: str, *, as_of: date | None = None, supplier_ids=None) -> int:
    as_of = as_of or timezone.localdate()
    inputs = collect_inputs(period, as_of, supplier_ids)
    suppliers = Supplier.objects.filter(Q(is_active=True) | Q(pk__in=inputs))
    if supplier_ids:
        suppliers = suppliers.filter(pk__in=supplier_ids)
    now, objs = timezone.now(), []
    for s in suppliers:
        res = calculate_all(inputs.get(s.pk, KPIInput()))
        objs.append(PerformanceScore(
            supplier=s, assessment_period=period, final_score=res.final,
            on_time_score=res.scores["on_time"], quantity_score=res.scores["quantity"],
            quality_score=res.scores["quality"],
            category=RecommendationFactory.create(res.final).category, calculated_at=now))
    # Upsert 1 query -> idempoten & aman dari duplikasi (unique supplier+periode)
    PerformanceScore.objects.bulk_create(
        objs, update_conflicts=True, unique_fields=["supplier", "assessment_period"],
        update_fields=["on_time_score", "quantity_score", "quality_score", "final_score", "category", "calculated_at"])
    return len(objs)


def rank_scores(scores) -> list:
    """Competition ranking: skor sama -> peringkat sama (aturan #6). O(n log n)."""
    valid = sorted((s for s in scores if s.final_score is not None), key=lambda s: -s.final_score)
    rank, prev = 0, None
    for i, s in enumerate(valid, 1):
        if s.final_score != prev:
            rank, prev = i, s.final_score
        s.rank = rank
    nodata = [s for s in scores if s.final_score is None]
    for s in nodata:
        s.rank = None
    return valid + nodata
