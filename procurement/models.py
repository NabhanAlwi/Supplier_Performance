from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Prefetch, Q
from django.utils import timezone

QTY = dict(max_digits=12, decimal_places=2)


class PurchaseOrderQuerySet(models.QuerySet):
    def with_receipts(self):
        """Prefetch 3 query tetap (PO, item, penerimaan+itemnya) -> tidak ada N+1."""
        return self.prefetch_related(
            "items", Prefetch("receipts", queryset=GoodsReceipt.objects.prefetch_related("items"))
        )


class PurchaseOrder(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Dipesan"
        PARTIAL = "partial", "Diterima sebagian"
        COMPLETED = "completed", "Selesai"
        CANCELLED = "cancelled", "Dibatalkan"

    number = models.CharField(max_length=20, unique=True, null=True, editable=False)
    supplier = models.ForeignKey("suppliers.Supplier", on_delete=models.PROTECT, related_name="purchase_orders")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="purchase_orders")
    order_date = models.DateField("Tanggal pesan", default=timezone.localdate)
    promised_date = models.DateField("Tanggal dijanjikan")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = PurchaseOrderQuerySet.as_manager()

    class Meta:
        ordering = ("-order_date", "-id")
        indexes = [models.Index(fields=["promised_date", "supplier"]), models.Index(fields=["status"])]
        constraints = [models.CheckConstraint(condition=Q(promised_date__gte=F("order_date")),
                                              name="po_promised_gte_order")]

    def __str__(self):
        return self.number or f"PO#{self.pk}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.number:
            self.number = f"PO-{self.order_date:%y%m}-{self.pk:04d}"
            type(self).objects.filter(pk=self.pk).update(number=self.number)


class PurchaseOrderItem(models.Model):
    po = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name="items")
    item_name = models.CharField("Nama barang", max_length=150)
    unit = models.CharField("Satuan", max_length=20, default="pcs")  # celah ERD: tanpa satuan KPI jumlah ambigu
    ordered_quantity = models.DecimalField("Jumlah dipesan", validators=[MinValueValidator(0.01)], **QTY)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(ordered_quantity__gt=0), name="poitem_qty_gt_0")]  # no div/0

    def __str__(self):
        return self.item_name


class GoodsReceipt(models.Model):
    number = models.CharField(max_length=20, unique=True, null=True, editable=False)
    po = models.ForeignKey(PurchaseOrder, on_delete=models.PROTECT, related_name="receipts")
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="receipts")
    receipt_date = models.DateField("Tanggal terima", default=timezone.localdate)

    class Meta:
        ordering = ("-receipt_date", "-id")

    def __str__(self):
        return self.number or f"GR#{self.pk}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.number:
            self.number = f"GR-{self.receipt_date:%y%m}-{self.pk:04d}"
            type(self).objects.filter(pk=self.pk).update(number=self.number)


class GoodsReceiptItem(models.Model):
    receipt = models.ForeignKey(GoodsReceipt, on_delete=models.CASCADE, related_name="items")
    po_item = models.ForeignKey(PurchaseOrderItem, on_delete=models.PROTECT, related_name="receipt_items")
    received_quantity = models.DecimalField(validators=[MinValueValidator(0)], **QTY)
    good_quantity = models.DecimalField(validators=[MinValueValidator(0)], **QTY)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(good_quantity__lte=F("received_quantity")), name="gri_good_lte_received"),
            models.CheckConstraint(condition=Q(received_quantity__gte=0, good_quantity__gte=0), name="gri_non_negative"),
            models.UniqueConstraint(fields=["receipt", "po_item"], name="gri_unique_item_per_receipt"),
        ]
