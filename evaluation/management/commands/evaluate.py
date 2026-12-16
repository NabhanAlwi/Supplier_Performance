from django.core.management.base import BaseCommand
from django.utils import timezone
from evaluation.services import evaluate_period


class Command(BaseCommand):
    help = "Hitung ulang KPI semua pemasok untuk satu periode (YYYY-MM). Cocok untuk cron."

    def add_arguments(self, parser):
        parser.add_argument("--period", default=timezone.localdate().strftime("%Y-%m"))

    def handle(self, *args, **o):
        self.stdout.write(f"{evaluate_period(o['period'])} skor dihitung untuk {o['period']}.")
