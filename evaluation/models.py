from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q

SCORE = dict(max_digits=5, decimal_places=2, null=True, blank=True)


class PerformanceScore(models.Model):
    supplier = models.ForeignKey("suppliers.Supplier", on_delete=models.CASCADE, related_name="scores")
    assessment_period = models.CharField(max_length=7, validators=[RegexValidator(r"^\d{4}-(0[1-9]|1[0-2])$")])
    on_time_score = models.DecimalField(**SCORE)
    quantity_score = models.DecimalField(**SCORE)
    quality_score = models.DecimalField(**SCORE)
    final_score = models.DecimalField(**SCORE)     # NULL = data belum tersedia (bukan 0)
    category = models.CharField(max_length=30)
    calculated_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["supplier", "assessment_period"], name="score_one_per_supplier_period"),
            models.CheckConstraint(condition=Q(final_score__isnull=True) | Q(final_score__range=(0, 100)),
                                   name="score_final_0_100"),
        ]
        indexes = [models.Index(fields=["assessment_period", "-final_score"])]

    def __str__(self):
        return f"{self.supplier} {self.assessment_period}: {self.final_score}"
