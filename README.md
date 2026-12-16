# Supplier Insight — Sistem Kinerja Pemasok (Django + PostgreSQL)

Implementasi makalah *Pengembangan Sistem Kinerja Pemasok Berbasis Web untuk UMKM*.

## Menjalankan
```bash
pip install -r requirements.txt
docker compose up -d db                      # PostgreSQL (atau USE_SQLITE=1 untuk dev cepat)
export DJANGO_DEBUG=1 DJANGO_SECRET_KEY=isi-acak-panjang
python manage.py migrate
python manage.py seed_demo                   # opsional, hanya saat DEBUG
python manage.py runserver
python manage.py test                        # 17 test
python manage.py createsuperuser             # otomatis berperan Admin
python manage.py evaluate --period 2026-09   # hitung ulang (cron-friendly)
```

## Arsitektur (MTV berlapis, Bab 3.6)
| Lapisan | Lokasi |
|---|---|
| Presentation | `templates/`, `*/views.py` (tipis) |
| Application | `evaluation/services.py`, `evaluation/kpi.py`, `evaluation/recommendation.py`, `procurement/services.py` |
| Domain murni | `procurement/domain.py` (tanpa query, mudah dites) |
| Data access | Django ORM + constraint di `*/models.py` |

Strategy Pattern → `evaluation/kpi.py` · Factory Pattern → `evaluation/recommendation.py`.

## Jejak kebutuhan
FR-01 `accounts/backends.py` · FR-02 `accounts/views.py` · FR-03 `suppliers/` · FR-04/05 `PurchaseOrder*` ·
FR-06/07 `GRCreateView` · FR-08–11 `kpi.py` · FR-12 `rank_scores` · FR-13 `RankingView(compare)` ·
FR-14 `RecommendationFactory` · FR-15 `RecommendationView` · NFR-02 `RoleRequiredMixin` ·
NFR-03/06 form validation + `CheckConstraint`/`UniqueConstraint` · BR-01…12 lihat komentar di kode & test.

## Keputusan desain di luar makalah (lihat penjelasan)
Satuan barang (`unit`), KPI per-item lalu dirata-rata, periode = bulan jatuh tempo PO, skor `NULL` = data belum tersedia.
