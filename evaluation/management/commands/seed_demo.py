import os
from datetime import timedelta
from decimal import Decimal as D
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from accounts.models import Role, User
from evaluation.services import evaluate_period
from procurement.models import GoodsReceipt, GoodsReceiptItem, PurchaseOrder, PurchaseOrderItem
from procurement.services import refresh_status
from suppliers.models import Supplier


class Command(BaseCommand):
    help = "Data demo (hanya DEBUG=1)."

    def handle(self, *a, **o):
        if not settings.DEBUG:
            raise CommandError("seed_demo hanya boleh dijalankan saat DJANGO_DEBUG=1.")
        pw = os.environ.get("DEMO_PASSWORD", "Demo-Pass-2026!")
        users = {}
        for role, email in ((Role.ADMIN, "admin@demo.id"), (Role.OWNER, "owner@demo.id"), (Role.STAFF, "staf@demo.id")):
            u, _ = User.objects.get_or_create(email=email, defaults={"username": email, "role": role, "first_name": role.label})
            u.set_password(pw); u.save(); users[role] = u
        today = timezone.localdate()
        # (nama, [(hari telat, kualitas baik %)]) -> A bagus, B sedang, C lemah
        spec = {"CV Sari Pangan": [(0, 1.0), (0, 0.98), (0, 0.95)],
                "UD Makmur Sejahtera": [(0, 0.92), (2, 0.9), (0, 0.9)],
                "Agro Segar Mandiri": [(4, 0.7), (6, 0.6), (3, 0.8)]}
        for name, runs in spec.items():
            s, _ = Supplier.objects.get_or_create(name=name, defaults={"contact": "0812-0000-0000", "category": "Bahan pokok"})
            for n, (late, good) in enumerate(runs):
                promised = today.replace(day=1) + timedelta(days=5 + n)
                po = PurchaseOrder.objects.create(supplier=s, created_by=users[Role.STAFF],
                                                  order_date=promised - timedelta(days=4), promised_date=promised)
                it = PurchaseOrderItem.objects.create(po=po, item_name="Beras premium", unit="kg", ordered_quantity=D(100))
                gr = GoodsReceipt.objects.create(po=po, received_by=users[Role.STAFF], receipt_date=promised + timedelta(days=late))
                GoodsReceiptItem.objects.create(receipt=gr, po_item=it, received_quantity=D(100), good_quantity=D(100 * good))
                refresh_status(po.pk)
        evaluate_period(today.strftime("%Y-%m"), as_of=today + timedelta(days=31))
        self.stdout.write(self.style.SUCCESS(f"Demo siap. Login admin@demo.id / owner@demo.id / staf@demo.id, password: {pw}"))
