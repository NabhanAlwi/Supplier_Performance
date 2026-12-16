"""Logika murni (tanpa query) untuk membaca status sebuah PO.
Dipakai bersama oleh modul status PO dan modul evaluasi -> satu sumber kebenaran."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class POAnalysis:
    completed_on: date | None        # tanggal saat SEMUA item sudah terpenuhi kumulatif
    ordered: dict                    # po_item_id -> jumlah dipesan
    received: dict                   # po_item_id -> total diterima (semua penerimaan bertahap)
    good: dict                       # po_item_id -> total kondisi baik
    has_receipts: bool


def analyze_po(po) -> POAnalysis:
    """Butuh po dari PurchaseOrder.objects.with_receipts(). Kompleksitas O(I + R), I=item, R=baris terima."""
    ordered = {i.pk: i.ordered_quantity for i in po.items.all()}
    received, good = defaultdict(Decimal), defaultdict(Decimal)
    completed_on = None
    receipts = sorted(po.receipts.all(), key=lambda r: (r.receipt_date, r.pk))
    for r in receipts:
        for gi in r.items.all():
            received[gi.po_item_id] += gi.received_quantity
            good[gi.po_item_id] += gi.good_quantity
        if completed_on is None and ordered and all(received[i] >= q for i, q in ordered.items()):
            completed_on = r.receipt_date  # penerimaan bertahap dijumlahkan (aturan bisnis #3)
    return POAnalysis(completed_on, ordered, received, good, bool(receipts))
