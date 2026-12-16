from django.core.management.base import BaseCommand

from qms.services import (check_thresholds, generate_periodic_reports, generate_pms_activities,
                          generate_planned_audits)


class Command(BaseCommand):
    help = ("Create PMS Activity records for schedules due soon, and Internal Audit records for "
            "the audit programme. Safe to run daily (e.g. cron).")

    def add_arguments(self, parser):
        parser.add_argument("--horizon-days", type=int, default=None,
                            help="Create activities due within this many days (default: setting)")

    def handle(self, *args, horizon_days=None, **options):
        created = generate_pms_activities(horizon_days=horizon_days)
        for r in created:
            self.stdout.write(f"Created {r.ref}: {r.title}")
        self.stdout.write(self.style.SUCCESS(f"{len(created)} PMS activities created."))
        audits = generate_planned_audits(horizon_days=horizon_days)
        for r in audits:
            self.stdout.write(f"Created {r.ref}: {r.title}")
        self.stdout.write(self.style.SUCCESS(f"{len(audits)} planned internal audits created."))
        reports = generate_periodic_reports(horizon_days=horizon_days)
        for r in reports:
            self.stdout.write(f"Created {r.ref}: {r.title}")
        self.stdout.write(self.style.SUCCESS(f"{len(reports)} periodic report(s) created."))
        breached = check_thresholds()
        for t in breached:
            self.stdout.write(f"Threshold breached: {t}")
        self.stdout.write(self.style.SUCCESS(f"{len(breached)} trend threshold(s) newly "
                                             "breached."))
