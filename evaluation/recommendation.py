"""Factory Pattern (Bab 3.8.2). Aturan berbasis data (threshold) -> tidak ada rantai if/elif."""
from abc import ABC
from dataclasses import dataclass

from .kpi import KPI_CONFIG

LABELS = {s.key: s.label.lower() for s, _ in KPI_CONFIG}


@dataclass(frozen=True)
class Recommendation:
    category: str
    action: str
    reason: str
    badge: str


class BaseRecommendation(ABC):
    category: str
    action: str
    badge: str

    def generate(self, score) -> Recommendation:
        return Recommendation(self.category, self.action, self._reason(score), self.badge)

    def _reason(self, score) -> str:
        vals = {k: getattr(score, f"{k}_score") for k in LABELS}
        vals = {k: v for k, v in vals.items() if v is not None}
        if not vals:
            return "Belum ada pesanan yang dapat dinilai pada periode ini."
        hi, lo = max(vals, key=vals.get), min(vals, key=vals.get)
        if vals[hi] == vals[lo]:
            return f"Seluruh indikator bernilai sama ({vals[hi]:.1f}%)."
        return (f"Terkuat pada {LABELS[hi]} ({vals[hi]:.1f}%); "
                f"perlu perhatian pada {LABELS[lo]} ({vals[lo]:.1f}%).")


class PriorityRecommendation(BaseRecommendation):
    category, action, badge = "Sangat Baik", "Prioritas pengadaan", "success"

class ConsiderRecommendation(BaseRecommendation):
    category, action, badge = "Baik", "Layak dipertimbangkan", "info"

class EvaluationRecommendation(BaseRecommendation):
    category, action, badge = "Cukup", "Perlu evaluasi sebelum pengadaan", "warning"

class SpecialEvaluation(BaseRecommendation):
    category, action, badge = "Kurang", "Evaluasi khusus sebelum dipilih", "danger"

class NoDataRecommendation(BaseRecommendation):
    category, action, badge = "Data belum tersedia", "Lengkapi data penerimaan", "secondary"


class RecommendationFactory:
    # Memakai >= pada batas bawah: skor 89.995 -> "Baik" (rentang di makalah 80-89,99 menyisakan celah desimal).
    _RULES = ((90, PriorityRecommendation), (80, ConsiderRecommendation),
              (70, EvaluationRecommendation), (0, SpecialEvaluation))

    @classmethod
    def create(cls, final_score) -> BaseRecommendation:
        if final_score is None:
            return NoDataRecommendation()
        for threshold, klass in cls._RULES:
            if final_score >= threshold:
                return klass()
        return SpecialEvaluation()
