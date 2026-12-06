"""Matching runs on the database (#89): reads waiting students and advisors, calls the pure engine in
domain/matching_batch.py, saves MatchingRun / MatchingResult and the new advisor assignments.

Used by: the weekly command `manage.py run_weekly_matching` (Sunday 22:00, D-20), the administrator's
"run now" (runMatchingNow, #129) and, later, the change request decision (#91, trigger change_request).
"""
import logging
import random
import threading
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, connections, transaction
from django.db.models import Count
from django.utils import timezone

from .domain import matching_batch
from .domain.admin_errors import MatchingRunInProgress
from .domain.errors import InvalidProfile
from .models import FAILED, FINISHED, RUNNING, AdvisorProfile, MatchingResult, MatchingRun, StudentProfile

logger = logging.getLogger(__name__)

STALE_RUN_AFTER = timedelta(minutes=30)       # a run that never finished (crash, restart) must not block forever


def _release_stale_runs():
    MatchingRun.objects.filter(status=RUNNING, started_at__lt=timezone.now() - STALE_RUN_AFTER).update(
        status=FAILED, finished_at=timezone.now())


def start_run(trigger, triggered_by=None, change_request=None):
    """Create the RUNNING row. Only one run at a time: the database rejects a second one (NFR-02)."""
    _release_stale_runs()
    try:
        with transaction.atomic():
            return MatchingRun.objects.create(
                trigger=trigger, triggered_by=triggered_by, change_request=change_request,
                seed=random.SystemRandom().randrange(2**31))
    except IntegrityError:
        raise MatchingRunInProgress()


def _student_input(profile):
    return matching_batch.StudentInput(
        id=profile.id, year=profile.year, department_id=profile.department_id,
        interests=frozenset(i.id for i in profile.interests.all()), registered_at=profile.user.date_joined)


def _advisor_inputs():
    counts = dict(StudentProfile.objects.filter(advisor__isnull=False).values_list("advisor_id")
                  .annotate(n=Count("id")))
    advisors = AdvisorProfile.objects.select_for_update().prefetch_related("interests")
    return [matching_batch.AdvisorInput(
        id=a.id, interests=frozenset(i.id for i in a.interests.all()), department_id=a.department_id,
        served_years=frozenset(a.served_years or ()), current_students=counts.get(a.id, 0), quota=a.quota)
        for a in advisors]


def execute_run(run_id, excluded_by_student=None, only_student_ids=None):
    """Run the batch for one RUNNING row and finish it. Never raises: a failure marks the run FAILED."""
    try:
        _execute(run_id, excluded_by_student or {}, only_student_ids)
    except Exception:                                   # the history must show FAILED, never a stuck RUNNING
        logger.exception("Matching run %s failed", run_id)
        MatchingRun.objects.filter(pk=run_id).update(status=FAILED, finished_at=timezone.now())


def _execute(run_id, excluded_by_student, only_student_ids):
    with transaction.atomic():
        run = MatchingRun.objects.select_for_update().get(pk=run_id)
        waiting = (StudentProfile.objects.select_for_update(of=("self",)).select_related("user")
                   .prefetch_related("interests").filter(advisor__isnull=True))
        if only_student_ids is not None:
            waiting = waiting.filter(pk__in=list(only_student_ids))
        students, by_id = [], {}
        for profile in waiting:
            student = _student_input(profile)
            try:
                matching_batch.validate_student(student)
            except InvalidProfile:                      # incomplete profile: stays waiting, never blocks the run
                logger.warning("Student %s skipped: invalid profile", profile.id)
                continue
            students.append(student)
            by_id[profile.id] = profile
        assignments = matching_batch.run_matching(students, _advisor_inputs(), excluded_by_student, seed=run.seed or 0)
        assigned = 0
        for a in assignments:
            result = MatchingResult.objects.create(
                run=run, student=by_id[a.student_id], advisor_id=a.advisor_id, round=a.round, score=a.score,
                same_department=a.same_department, serves_student_year=a.serves_student_year)
            if a.matched:
                result.shared_interests.set(a.shared_interests)
                StudentProfile.objects.filter(pk=a.student_id, advisor__isnull=True).update(advisor_id=a.advisor_id)
                assigned += 1
        run.status, run.finished_at = FINISHED, timezone.now()
        run.processed_count, run.assigned_count = len(assignments), assigned
        run.waiting_count = len(assignments) - assigned
        run.save(update_fields=["status", "finished_at", "processed_count", "assigned_count", "waiting_count"])


def dispatch_run(run_id):
    """Run in the background so the request returns 202 at once (runMatchingNow). Tests set
    MATCHING_RUN_ASYNC = False to run it inline."""
    if not getattr(settings, "MATCHING_RUN_ASYNC", True):
        execute_run(run_id)
        return
    threading.Thread(target=_thread_main, args=(run_id,), name=f"matching-run-{run_id}", daemon=True).start()


def _thread_main(run_id):
    try:
        execute_run(run_id)
    finally:
        connections.close_all()                         # this thread's own connection
