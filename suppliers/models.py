from django.db import models
from django.db.models.functions import Lower


class Supplier(models.Model):
    code = models.CharField(max_length=20, unique=True, null=True, editable=False)
    name = models.CharField("Nama pemasok", max_length=150)
    category = models.CharField("Kategori", max_length=80, blank=True)
    address = models.TextField("Alamat", blank=True)
    contact = models.CharField("Kontak", max_length=100)
    is_active = models.BooleanField("Aktif", default=True)

    class Meta:
        ordering = ("name",)
        constraints = [models.UniqueConstraint(Lower("name"), name="supplier_name_ci_unique")]  # BR-02

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.code:  # kode dari PK -> bebas race condition
            self.code = f"SUP-{self.pk:04d}"
            type(self).objects.filter(pk=self.pk).update(code=self.code)
