from .domain import analyze_po
from .models import PurchaseOrder


def refresh_status(po_id: int) -> None:
    po = PurchaseOrder.objects.with_receipts().get(pk=po_id)
    if po.status == PurchaseOrder.Status.CANCELLED:
        return
    a = analyze_po(po)
    S = PurchaseOrder.Status
    new = S.COMPLETED if a.completed_on else S.PARTIAL if a.has_receipts else S.OPEN
    if new != po.status:
        po.status = new
        po.save(update_fields=["status"])
