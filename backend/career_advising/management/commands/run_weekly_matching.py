"""The weekly assignment run (D-20, FR-14): `python manage.py run_weekly_matching`.

Schedule it for Sunday 22:00 Europe/Istanbul, for example with cron on the server:
    0 22 * * 0  cd /app && python manage.py run_weekly_matching
"""
from django.core.management.base import BaseCommand, CommandError

from career_advising import matching_service
from career_advising.domain.admin_errors import MatchingRunInProgress
from career_advising.models import MatchingRun


class Command(BaseCommand):
    help = "Assign every waiting student to an advisor (scheduled run, trigger=scheduled)."

    def handle(self, *args, **options):
        try:
            run = matching_service.start_run("scheduled")
        except MatchingRunInProgress:
            raise CommandError("A matching run is already in progress.")
        matching_service.execute_run(run.id)
        run = MatchingRun.objects.get(pk=run.id)
        self.stdout.write(f"Run {run.id}: {run.status}, processed {run.processed_count}, "
                          f"assigned {run.assigned_count}, waiting {run.waiting_count}")
        if run.status != "COMPLETED":
            raise CommandError("The matching run failed; see the log.")
