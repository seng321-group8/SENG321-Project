"""Appointment use cases (#90): request, list, details, confirm, reject, cancel, outcome, .ics (FR-22..FR-31).
Response dictionaries use the names of openapi.yaml. Notifications are queued after commit."""
from functools import partial

from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.utils import timezone

from .. import notifications
from ..admin_api.services import as_uuid
from ..domain import appointment_flow as flow
from ..domain.appointment_errors import (
    AppointmentNotConfirmed,
    MeetingLinkNeeded,
    OneActiveAppointment,
    OnlineNotOffered,
    SlotAlreadyBooked,
)
from ..domain.appointment_rules import ACTIVE_STATUSES, CONFIRMED
from ..domain.errors import Forbidden, NotFound, ValidationFailed
from ..domain.ics import build_ics
from ..integrations import try_create_meet_link, try_delete_calendar_event
from ..models import AdvisorProfile, Appointment, OfficeHour, StudentProfile

STUDENT, ADVISOR = "student", "advisor"
DOMAIN = "ankarabilim.edu.tr"


def _iso(value):
    return timezone.localtime(value).isoformat() if value else None


def appointment_dict(item):
    confirmed = item.status == CONFIRMED
    return {
        "id": str(item.id),
        "officeHourId": str(item.office_hour_id),
        "studentId": str(item.student_id),
        "advisorId": str(item.advisor_id),
        "startAt": _iso(item.start_at),
        "endAt": _iso(item.end_at),
        "meetingType": item.meeting_type,
        "status": item.status,
        "location": item.location or None,
        "meetingLink": (item.meeting_link or None) if confirmed else None,
        "meetingLinkSource": (item.meeting_link_source or None) if confirmed else None,
        "note": item.note,
        "cancelledBy": item.cancelled_by or None,
        "cancellationReason": item.cancellation_reason or None,
        "rejectionReason": item.rejection_reason or None,
        "calendarUrl": f"/appointments/{item.id}/calendar.ics" if confirmed else None,
    }


# ---------- who is who ----------

def _student_of(user):
    profile = StudentProfile.objects.filter(user=user).first()
    if profile is None:
        raise Forbidden()
    return profile


def _advisor_of(user):
    advisor = AdvisorProfile.objects.filter(user=user).first()
    if advisor is None:
        raise Forbidden()
    return advisor


def _query():
    return Appointment.objects.select_related("student__user", "advisor__user", "office_hour")


def _load(appointment_id, lock=False):
    query = _query().select_for_update(of=("self",)) if lock else _query()
    item = query.filter(id=as_uuid(appointment_id)).first()
    if item is None:
        raise NotFound("Appointment not found.")
    return item


def _actor(user, item):
    """'student' or 'advisor' when the user is a party of the appointment, else 403."""
    if item.student.user_id == user.id:
        return STUDENT
    if item.advisor.user_id == user.id:
        return ADVISOR
    raise Forbidden()


def _require_advisor(user, item):
    if _actor(user, item) != ADVISOR:
        raise Forbidden()


# ---------- request ----------

def request_appointment(user, office_hour_id, start_at, meeting_type, note=""):
    with transaction.atomic():
        student = StudentProfile.objects.select_for_update().filter(user=user).first()   # serialises one student
        if student is None or student.advisor_id is None:
            raise Forbidden("You can only book your own advisor's slots.")
        office_hour = OfficeHour.objects.select_related("advisor").filter(id=office_hour_id).first()
        if office_hour is None:
            raise NotFound("Office hour not found.")
        if office_hour.advisor_id != student.advisor_id:
            raise Forbidden("You can only book your own advisor's slots.")
        if meeting_type == flow.ONLINE and not office_hour.advisor.offers_online:
            raise OnlineNotOffered()
        end_at = flow.check_start_time(start_at, office_hour.day_of_week, office_hour.start_time, office_hour.end_time,
                                       timezone.now(), timezone.get_current_timezone())
        active = Appointment.objects.filter(status__in=ACTIVE_STATUSES)
        if active.filter(student=student).exists():
            raise OneActiveAppointment()
        if active.filter(advisor_id=office_hour.advisor_id, start_at=start_at).exists():
            raise SlotAlreadyBooked()
        try:
            with transaction.atomic():
                item = Appointment.objects.create(
                    student=student, advisor_id=office_hour.advisor_id, office_hour=office_hour,
                    start_at=start_at, end_at=end_at, meeting_type=meeting_type,
                    location=office_hour.location if meeting_type == flow.IN_PERSON else "", note=(note or "").strip())
        except IntegrityError:          # two requests at the same time: the partial unique indexes decide (NFR-03)
            if active.filter(student=student).exists():
                raise OneActiveAppointment()
            raise SlotAlreadyBooked()
        notifications.queue_request_email(item.pk)
    return appointment_dict(_query().get(pk=item.pk))


# ---------- read ----------

def list_appointments(user, status=None):
    if status is not None and status not in {s for s, _ in Appointment.STATUSES}:
        raise ValidationFailed(details=[{"field": "status", "message": "Unknown status."}])
    role = getattr(user, "role", None)
    if role == "STUDENT":
        query = _query().filter(student=_student_of(user))
    elif role == "ADVISOR":
        query = _query().filter(advisor=_advisor_of(user))
    else:
        raise Forbidden()
    if status:
        query = query.filter(status=status)
    return [appointment_dict(item) for item in query]


def get_appointment(user, appointment_id):
    item = _load(appointment_id)
    _actor(user, item)
    return appointment_dict(item)


# ---------- advisor decisions ----------

@transaction.atomic
def confirm_appointment(user, appointment_id, meeting_link=None):
    item = _load(appointment_id, lock=True)
    _require_advisor(user, item)
    status = flow.confirm(item.status)
    if item.meeting_type == flow.ONLINE:
        link, source = None, ""
        if item.advisor.google_calendar_connected:
            link = try_create_meet_link(item)
            source = "google_meet"
        if not link:
            link, source = (meeting_link or "").strip(), "manual"
        if not link:
            raise MeetingLinkNeeded()
        item.meeting_link, item.meeting_link_source = link, source
    item.status = status
    item.save(update_fields=["status", "meeting_link", "meeting_link_source"])
    notifications.queue_decision_emails(item.pk, True)
    return appointment_dict(item)


@transaction.atomic
def reject_appointment(user, appointment_id, reason):
    item = _load(appointment_id, lock=True)
    _require_advisor(user, item)
    item.status = flow.reject(item.status)
    item.rejection_reason = reason.strip()
    item.save(update_fields=["status", "rejection_reason"])
    notifications.queue_decision_emails(item.pk, False)
    return appointment_dict(item)


@transaction.atomic
def mark_outcome(user, appointment_id, outcome):
    item = _load(appointment_id, lock=True)
    _require_advisor(user, item)
    item.status = flow.mark_outcome(item.status, outcome, item.start_at, timezone.now())
    item.save(update_fields=["status"])
    return appointment_dict(item)


# ---------- cancel (student or advisor) ----------

@transaction.atomic
def cancel_appointment(user, appointment_id, reason):
    item = _load(appointment_id, lock=True)
    actor = _actor(user, item)
    now = timezone.now()
    was_confirmed = item.status == CONFIRMED
    item.status = flow.cancel(item.status, item.start_at, now)
    item.cancelled_by, item.cancellation_reason, item.cancelled_at = actor, reason.strip(), now
    item.save(update_fields=["status", "cancelled_by", "cancellation_reason", "cancelled_at"])
    notifications.queue_cancellation_emails(item.pk, was_confirmed, actor)
    if was_confirmed and item.calendar_event_id:
        transaction.on_commit(partial(try_delete_calendar_event, item))
    return appointment_dict(item)


# ---------- .ics ----------

def calendar_file(user, appointment_id):
    item = _load(appointment_id)
    _actor(user, item)
    if item.status != CONFIRMED:
        raise AppointmentNotConfirmed()
    advisor, student = item.advisor.user, item.student.user
    where = item.meeting_link if item.meeting_type == flow.ONLINE else item.location
    text = build_ics(
        uid=f"appointment-{item.pk}@{DOMAIN}",
        summary=f"Career advising: {student.get_full_name() or student.email} - {advisor.get_full_name() or advisor.email}",
        start=item.start_at, end=item.end_at, description=f"Meeting type: {item.meeting_type}",
        location=where or None, url=item.meeting_link or None, method="PUBLISH",
    )
    response = HttpResponse(text, content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="appointment.ics"'
    return response
