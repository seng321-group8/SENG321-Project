"""Advisor change request workflow (D-21, FR-38).

The decision, rematch history, assignment and appointment cancellation commit
together. Mail is queued only after the database transaction succeeds.
"""

import logging
import uuid

from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils import timezone

from .. import matching_service, notifications
from ..domain import matching_batch
from ..domain.appointment_rules import ACTIVE_STATUSES, CANCELLED
from ..domain.errors import DomainError, NotFound, ValidationFailed
from ..models import (
    APPROVED,
    FINISHED,
    PENDING,
    REJECTED,
    AdvisorChangeRequest,
    Appointment,
    MatchingResult,
    StudentProfile,
)

logger = logging.getLogger(__name__)


class PendingRequestExists(DomainError):
    status_code = 409
    code = "PENDING_REQUEST_EXISTS"
    default_message = "You already have a pending advisor change request."


class RequestAlreadyDecided(DomainError):
    status_code = 409
    code = "REQUEST_ALREADY_DECIDED"
    default_message = "This request has already been decided."


class AdvisorAssignmentChanged(DomainError):
    status_code = 409
    code = "ADVISOR_ASSIGNMENT_CHANGED"
    default_message = "The student's advisor changed while this request was pending."


def _iso(value):
    return timezone.localtime(value).isoformat() if value else None


def request_data(change):
    """Use the exact field names and nullable fields of AdvisorChangeRequest."""
    return {
        "id": str(change.id),
        "studentId": str(change.student_id),
        "studentName": change.student.user.get_full_name() or change.student.user.email,
        "currentAdvisorId": str(change.current_advisor_id),
        "newAdvisorId": str(change.new_advisor_id) if change.new_advisor_id else None,
        "reason": change.reason,
        "explanation": change.explanation,
        "status": change.status,
        "outcome": change.outcome or None,
        "decisionNote": change.decision_note or None,
        "createdAt": _iso(change.created_at),
        "decidedAt": _iso(change.decided_at),
    }


def list_requests(user, status=None):
    requests = AdvisorChangeRequest.objects.select_related("student__user")
    if user.role == "STUDENT":
        requests = requests.filter(student__user=user)
    if status:
        requests = requests.filter(status=status)
    return [request_data(change) for change in requests]


def create_request(user, reason, explanation):
    try:
        with transaction.atomic():
            student = StudentProfile.objects.select_for_update().filter(user=user).first()
            if student is None or student.advisor_id is None:
                raise ValidationFailed(
                    details=[{"field": "advisor", "message": "An assigned advisor is required."}])
            if AdvisorChangeRequest.objects.filter(student=student, status=PENDING).exists():
                raise PendingRequestExists()
            change = AdvisorChangeRequest.objects.create(
                student=student, current_advisor_id=student.advisor_id,
                reason=reason, explanation=explanation)
    except IntegrityError:
        # The partial unique constraint also protects simultaneous requests.
        raise PendingRequestExists()
    return request_data(change)


def _send_change_mail(subject, message, recipient):
    try:
        send_mail(subject, message, None, [recipient])
    except Exception:
        logger.exception("Advisor change e-mail failed for %s", recipient)


def _queue_change_mail(subject, message, recipient):
    transaction.on_commit(lambda: _send_change_mail(subject, message, recipient))


def _record_rematch(change, student, admin_user):
    """Use Fatima's pure rematch engine and persist one change-request matching run."""
    run = matching_service.start_run("change_request", triggered_by=admin_user, change_request=change)
    assignment = matching_batch.rematch_student(
        matching_service._student_input(student),
        matching_service._advisor_inputs(),
        change.current_advisor_id,
        seed=run.seed or 0,
    )
    result = MatchingResult.objects.create(
        run=run, student=student, advisor_id=assignment.advisor_id,
        round=assignment.round, score=assignment.score,
        same_department=assignment.same_department,
        serves_student_year=assignment.serves_student_year,
    )
    if assignment.matched:
        result.shared_interests.set(assignment.shared_interests)
    run.status = FINISHED
    run.finished_at = timezone.now()
    run.processed_count = 1
    run.assigned_count = int(assignment.matched)
    run.waiting_count = int(not assignment.matched)
    run.save(update_fields=[
        "status", "finished_at", "processed_count", "assigned_count", "waiting_count"])
    return assignment


def decide_request(request_id, admin_user, decision, note=""):
    try:
        request_uuid = uuid.UUID(str(request_id))
    except ValueError:
        raise NotFound()

    with transaction.atomic():
        change = AdvisorChangeRequest.objects.select_for_update().filter(pk=request_uuid).first()
        if change is None:
            raise NotFound()
        if change.status != PENDING:
            raise RequestAlreadyDecided()

        now = timezone.now()
        if decision == REJECTED:
            change.status = REJECTED
        else:
            student = (StudentProfile.objects.select_for_update()
                       .select_related("user")
                       .prefetch_related("interests")
                       .get(pk=change.student_id))
            if student.advisor_id != change.current_advisor_id:
                raise AdvisorAssignmentChanged()
            assignment = _record_rematch(change, student, admin_user)
            change.status = APPROVED
            if assignment.matched:
                change.outcome = "reassigned"
                change.new_advisor_id = assignment.advisor_id
                student.advisor_id = assignment.advisor_id
                student.save(update_fields=["advisor"])
                future_appointments = Appointment.objects.filter(
                    student=student, advisor_id=change.current_advisor_id,
                    start_at__gt=now, status__in=ACTIVE_STATUSES,
                )
                cancelled = list(future_appointments.values_list("id", "status"))
                future_appointments.update(
                    status=CANCELLED, cancelled_at=now,
                    cancellation_reason="Advisor change approved.",
                )
                for appointment_id, previous_status in cancelled:
                    notifications.queue_cancellation_emails(
                        appointment_id, previous_status == "CONFIRMED", actor="system")
                if not cancelled:
                    _queue_change_mail(
                        "Student advisor change approved",
                        "A student's advisor change was approved.",
                        change.current_advisor.user.email,
                    )
            else:
                change.outcome = "kept_current_advisor"
                _queue_change_mail(
                    "Advisor change request outcome",
                    "Your request was approved, but no other advisor is available. Your current advisor and appointments remain unchanged.",
                    student.user.email,
                )

        change.decision_note = note
        change.decided_by = admin_user
        change.decided_at = now
        change.save(update_fields=[
            "status", "outcome", "new_advisor", "decision_note", "decided_by", "decided_at"])
        return request_data(change)
