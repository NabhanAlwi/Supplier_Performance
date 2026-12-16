"""Strategy Pattern (Bab 3.8.1) + bobot KPI (2.5.4). Murni Python: mudah di-unit-test."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

HUNDRED = Decimal(100)


def _q(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass
class KPIInput:
    orders_evaluated: int = 0
    orders_on_time: int = 0
    quantity_pairs: list = field(default_factory=list)   # [(dipesan, diterima)] per item
    quality_pairs: list = field(default_factory=list)    # [(diterima, baik)] per item


class KPIStrategy(ABC):
    key: str
    label: str

    @abstractmethod
    def calculate(self, data: KPIInput) -> Decimal | None:
        """Return 0..100, atau None bila data belum cukup (BUKAN 0)."""


class OnTimeStrategy(KPIStrategy):
    key, label = "on_time", "Ketepatan waktu"

    def calculate(self, data):
        if data.orders_evaluated == 0:
            return None
        return _q(Decimal(data.orders_on_time) / data.orders_evaluated * HUNDRED)


class QuantityStrategy(KPIStrategy):
    """1 - |Qd - Qr| / Qd per item, dibatasi 0..100, lalu dirata-rata antar item.
    Dirata-rata per item (bukan dijumlah) karena satuan item berbeda (kg vs pcs)."""
    key, label = "quantity", "Kesesuaian jumlah"

    def calculate(self, data):
        if not data.quantity_pairs:
            return None
        vals = []
        for ordered, received in data.quantity_pairs:
            if ordered <= 0:
                raise ValueError("Jumlah dipesan harus > 0.")
            vals.append(max(Decimal(0), (1 - abs(ordered - received) / ordered) * HUNDRED))
        return _q(sum(vals) / len(vals))


class QualityStrategy(KPIStrategy):
    key, label = "quality", "Kualitas barang"

    def calculate(self, data):
        vals = [good / received * HUNDRED for received, good in data.quality_pairs if received > 0]
        return _q(sum(vals) / len(vals)) if vals else None


# OCP: indikator baru = tambah satu baris di sini, tanpa ubah service/view lain.
KPI_CONFIG = (
    (OnTimeStrategy(), Decimal("0.30")),
    (QuantityStrategy(), Decimal("0.30")),
    (QualityStrategy(), Decimal("0.40")),
)
assert sum(w for _, w in KPI_CONFIG) == 1, "Total bobot KPI harus 100%"


@dataclass(frozen=True)
class KPIResult:
    scores: dict          # key -> Decimal | None
    final: Decimal | None


def calculate_all(data: KPIInput) -> KPIResult:
    scores = {s.key: s.calculate(data) for s, _ in KPI_CONFIG}
    if any(v is None for v in scores.values()):
        return KPIResult(scores, None)   # aturan bisnis #5: tampilkan "belum tersedia", bukan skor 0
    return KPIResult(scores, _q(sum(scores[s.key] * w for s, w in KPI_CONFIG)))
