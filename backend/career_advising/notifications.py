"""Appointment e-mail and calendar attachments (#130).

Call queue functions inside the appointment transaction. They deliver after commit.
"""

import logging

from django.conf import settings
from django.core.mail import EmailMessage
from django.db import transaction
from django.utils import timezone

from .domain.ics import build_ics
from .models import ONLINE, Appointment

logger = logging.getLogger(__name__)
DOMAIN = "ankarabilim.edu.tr"


def _load(appointment_id):
    return Appointment.objects.select_related("student__user", "advisor__user").get(pk=appointment_id)


def _name(user):
    return user.get_full_name() or user.email


def _when(appointment):
    return timezone.localtime(appointment.start_at).strftime("%d.%m.%Y %H:%M")


def _where(appointment):
    """The room for an in-person meeting, the link for an online one (shown by calendar apps)."""
    return appointment.meeting_link if appointment.meeting_type == ONLINE else appointment.location


def appointment_ics(appointment, method="PUBLISH", sequence=0):
    student, advisor = appointment.student.user, appointment.advisor.user
    return build_ics(
        uid=appointment.calendar_event_id or f"appointment-{appointment.pk}@{DOMAIN}",
        summary=f"Career advising: {_name(student)} and {_name(advisor)}",
        start=appointment.start_at, end=appointment.end_at,
        description=appointment.note, location=_where(appointment) or None,
        url=appointment.meeting_link or None,
        organizer=(_name(advisor), advisor.email),
        attendees=[(_name(student), student.email)],
        method=method, sequence=sequence,
    )


def _send(subject, body, recipient, calendar=None):
    try:
        message = EmailMessage(subject, body, settings.DEFAULT_FROM_EMAIL, [recipient])
        if calendar:
            message.attach("appointment.ics", calendar, "text/calendar")
        message.send()
    except Exception:
        logger.exception("Appointment e-mail failed for %s", recipient)


def send_request_email(appointment_id):
    appointment = _load(appointment_id)
    _send(
        f"New appointment request - {_when(appointment)}",
        f"{_name(appointment.student.user)} requested an appointment on {_when(appointment)}.\n"
        f"Review it at {settings.FRONTEND_URL}.",
        appointment.advisor.user.email,
    )


def send_decision_emails(appointment_id, approved):
    appointment = _load(appointment_id)
    advisor, student = appointment.advisor.user, appointment.student.user
    if not approved:
        _send(f"Appointment request rejected - {_when(appointment)}",
              f"{_name(advisor)} rejected your request for {_when(appointment)}. "
              f"Choose another slot at {settings.FRONTEND_URL}.", student.email)
        return
    calendar = appointment_ics(appointment, method="REQUEST")
    label = "Meeting link" if appointment.meeting_type == ONLINE else "Location"
    body = f"Your appointment on {_when(appointment)} is confirmed.\n{label}: {_where(appointment) or '-'}"
    _send(f"Appointment confirmed - {_when(appointment)}", body, student.email, calendar)
    _send(f"Appointment confirmed - {_when(appointment)}", body, advisor.email, calendar)


def send_cancellation_emails(appointment_id, was_confirmed, actor="system"):
    appointment = _load(appointment_id)
    calendar = appointment_ics(appointment, method="CANCEL", sequence=1) if was_confirmed else None
    recipients = {
        "student": [appointment.advisor.user.email] + ([appointment.student.user.email] if was_confirmed else []),
        "advisor": [appointment.student.user.email] + ([appointment.advisor.user.email] if was_confirmed else []),
        "system": [appointment.student.user.email, appointment.advisor.user.email],
    }[actor]
    for recipient in recipients:
        _send(f"Appointment cancelled - {_when(appointment)}",
              f"The appointment on {_when(appointment)} was cancelled. "
              f"Reason: {appointment.cancellation_reason or '-'}", recipient, calendar)


def queue_request_email(appointment_id):
    transaction.on_commit(lambda: send_request_email(appointment_id))


def queue_decision_emails(appointment_id, approved):
    transaction.on_commit(lambda: send_decision_emails(appointment_id, approved))


def queue_cancellation_emails(appointment_id, was_confirmed, actor="system"):
    transaction.on_commit(lambda: send_cancellation_emails(appointment_id, was_confirmed, actor))
