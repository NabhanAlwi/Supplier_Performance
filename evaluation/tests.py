from datetime import date
from decimal import Decimal as D

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from accounts.models import Role, User
from procurement.forms import GoodsReceiptItemForm
from procurement.models import GoodsReceipt, GoodsReceiptItem, PurchaseOrder, PurchaseOrderItem
from procurement.services import refresh_status
from suppliers.models import Supplier
from .kpi import KPIInput, OnTimeStrategy, QualityStrategy, QuantityStrategy, calculate_all
from .models import PerformanceScore
from .recommendation import RecommendationFactory
from .services import evaluate_period, rank_scores

PERIOD, AS_OF = "2026-09", date(2026, 9, 30)


class KPIStrategyTests(SimpleTestCase):
    def test_paper_examples(self):                       # makalah 2.5.1-2.5.3
        self.assertEqual(OnTimeStrategy().calculate(KPIInput(10, 8)), D("80.00"))
        self.assertEqual(QuantityStrategy().calculate(KPIInput(quantity_pairs=[(D(100), D(95))])), D("95.00"))
        self.assertEqual(QualityStrategy().calculate(KPIInput(quality_pairs=[(D(100), D(90))])), D("90.00"))

    def test_final_score_simulation(self):               # makalah 2.5.5 -> 91,5
        d = KPIInput(10, 9, [(D(100), D(95))], [(D(100), D(90))])
        self.assertEqual(calculate_all(d).final, D("91.50"))

    def test_no_data_is_none_not_zero(self):             # aturan bisnis #5
        r = calculate_all(KPIInput())
        self.assertIsNone(r.final)
        self.assertTrue(all(v is None for v in r.scores.values()))

    def test_over_delivery_is_penalised_and_clamped(self):
        self.assertEqual(QuantityStrategy().calculate(KPIInput(quantity_pairs=[(D(100), D(120))])), D("80.00"))
        self.assertEqual(QuantityStrategy().calculate(KPIInput(quantity_pairs=[(D(10), D(50))])), D("0.00"))

    def test_zero_ordered_rejected_and_all_damaged(self):
        with self.assertRaises(ValueError):
            QuantityStrategy().calculate(KPIInput(quantity_pairs=[(D(0), D(5))]))
        self.assertEqual(QualityStrategy().calculate(KPIInput(quality_pairs=[(D(10), D(0))])), D("0.00"))

    def test_mixed_units_are_not_summed(self):
        d = KPIInput(quantity_pairs=[(D(100), D(100)), (D(1), D(0))])   # 100 kg sempurna + 1 pcs hilang
        self.assertEqual(QuantityStrategy().calculate(d), D("50.00"))


class FactoryTests(SimpleTestCase):
    def test_boundaries(self):
        c = lambda x: RecommendationFactory.create(D(x)).category
        self.assertEqual(c("90"), "Sangat Baik"); self.assertEqual(c("89.995"), "Baik")
        self.assertEqual(c("80"), "Baik"); self.assertEqual(c("79.99"), "Cukup")
        self.assertEqual(c("70"), "Cukup"); self.assertEqual(c("69.99"), "Kurang")
        self.assertEqual(RecommendationFactory.create(None).category, "Data belum tersedia")


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user("s@x.id", "s@x.id", "Pw-12345-xx", role=Role.STAFF)
        cls.owner = User.objects.create_user("o@x.id", "o@x.id", "Pw-12345-xx", role=Role.OWNER)
        cls.sup = Supplier.objects.create(name="A", contact="1")

    def po(self, promised, qty=100, supplier=None):
        po = PurchaseOrder.objects.create(supplier=supplier or self.sup, created_by=self.staff,
                                          order_date=date(2026, 9, 1), promised_date=promised)
        return po, PurchaseOrderItem.objects.create(po=po, item_name="Beras", unit="kg", ordered_quantity=D(qty))

    def receive(self, po, item, on, recv, good):
        gr = GoodsReceipt.objects.create(po=po, received_by=self.staff, receipt_date=on)
        GoodsReceiptItem.objects.create(receipt=gr, po_item=item, received_quantity=D(recv), good_quantity=D(good))
        refresh_status(po.pk)


class EvaluationServiceTests(Base):
    def score(self):
        evaluate_period(PERIOD, as_of=AS_OF)
        return PerformanceScore.objects.get(supplier=self.sup, assessment_period=PERIOD)

    def test_mixed_orders(self):
        p1, i1 = self.po(date(2026, 9, 10)); self.receive(p1, i1, date(2026, 9, 9), 100, 100)
        p2, i2 = self.po(date(2026, 9, 10)); self.receive(p2, i2, date(2026, 9, 12), 100, 80)
        s = self.score()
        self.assertEqual((s.on_time_score, s.quantity_score, s.quality_score), (D("50"), D("100"), D("90")))
        self.assertEqual(s.final_score, D("81.00")); self.assertEqual(s.category, "Baik")

    def test_overdue_unfinished_counts_late_and_quality_ignores_it(self):
        p1, i1 = self.po(date(2026, 9, 10)); self.receive(p1, i1, date(2026, 9, 9), 100, 100)
        self.po(date(2026, 9, 15))                       # tak pernah diterima, sudah lewat
        s = self.score()
        self.assertEqual(s.on_time_score, D("50.00")); self.assertEqual(s.quantity_score, D("50.00"))
        self.assertEqual(s.quality_score, D("100.00"))

    def test_not_yet_due_is_excluded_and_no_data_is_null(self):
        self.po(date(2026, 9, 20))
        evaluate_period(PERIOD, as_of=date(2026, 9, 5))
        s = PerformanceScore.objects.get(supplier=self.sup)
        self.assertIsNone(s.final_score); self.assertEqual(s.category, "Data belum tersedia")

    def test_partial_receipts_are_summed(self):
        p, i = self.po(date(2026, 9, 10))
        self.receive(p, i, date(2026, 9, 8), 60, 60)
        p.refresh_from_db(); self.assertEqual(p.status, PurchaseOrder.Status.PARTIAL)
        self.receive(p, i, date(2026, 9, 9), 40, 40)
        p.refresh_from_db(); self.assertEqual(p.status, PurchaseOrder.Status.COMPLETED)
        self.assertEqual(self.score().on_time_score, D("100.00"))

    def test_idempotent_upsert_and_tie_ranking(self):
        b = Supplier.objects.create(name="B", contact="1")
        for sup in (self.sup, b):
            p, i = self.po(date(2026, 9, 10), supplier=sup); self.receive(p, i, date(2026, 9, 9), 100, 100)
        evaluate_period(PERIOD, as_of=AS_OF); evaluate_period(PERIOD, as_of=AS_OF)
        self.assertEqual(PerformanceScore.objects.count(), 2)
        ranked = rank_scores(list(PerformanceScore.objects.all()))
        self.assertEqual([s.rank for s in ranked], [1, 1])


class ReceiptValidationAndAccessTests(Base):
    def test_good_cannot_exceed_received(self):
        f = GoodsReceiptItemForm({"po_item_id": 1, "received_quantity": "10", "good_quantity": "11"})
        self.assertFalse(f.is_valid()); self.assertIn("good_quantity", f.errors)

    def test_goods_receipt_flow_updates_score(self):
        p, i = self.po(date(2026, 9, 10))
        self.client.force_login(self.staff)
        r = self.client.post(reverse("procurement:gr_create"), {
            "po": p.pk, "receipt_date": "2026-09-09", "form-TOTAL_FORMS": 1, "form-INITIAL_FORMS": 1,
            "form-0-po_item_id": i.pk, "form-0-received_quantity": "100", "form-0-good_quantity": "90"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(PerformanceScore.objects.get(supplier=self.sup).quality_score, D("90.00"))

    def test_tampered_item_id_rejected(self):
        p, i = self.po(date(2026, 9, 10)); _, other = self.po(date(2026, 9, 10))
        self.client.force_login(self.staff)
        r = self.client.post(reverse("procurement:gr_create"), {
            "po": p.pk, "receipt_date": "2026-09-09", "form-TOTAL_FORMS": 1, "form-INITIAL_FORMS": 1,
            "form-0-po_item_id": other.pk, "form-0-received_quantity": "5", "form-0-good_quantity": "5"})
        self.assertEqual(r.status_code, 400); self.assertEqual(GoodsReceipt.objects.count(), 0)

    def test_role_based_access(self):                     # BR-01, pengujian #14
        url = reverse("evaluation:dashboard")
        self.assertEqual(self.client.get(url).status_code, 302)           # anonim -> login
        self.client.force_login(self.staff); self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.owner); self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get(reverse("suppliers:list")).status_code, 403)

    def test_email_login(self):
        self.assertTrue(self.client.login(username="O@X.id", password="Pw-12345-xx"))
        self.assertFalse(self.client.login(username="o@x.id", password="salah"))
