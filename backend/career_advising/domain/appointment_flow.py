"""Appointment rules of the API (#90, FR-22..FR-31, D-18, D-29). Pure Python: no Django imports.

Same states and the same 30-minute lock as domain/appointment_rules.py; the checks here raise the error codes
of openapi.yaml (APPOINTMENT_STATE_CONFLICT, SLOT_ALREADY_BOOKED, ...).
"""
from datetime import datetime

from . import office_hours
from .appointment_errors import AppointmentStateConflict, InvalidStartTime
from .appointment_rules import (
    ACTIVE_STATUSES,
    CANCELLED,
    COMPLETED,
    CONFIRMED,
    NO_SHOW,
    REJECTED,
    REQUESTED,
    can_cancel,
)
from .errors import CancellationWindowClosed

SLOT = office_hours.SLOT
ONLINE, IN_PERSON = "online", "in_person"        # values of openapi.yaml MeetingType (lowercase)
MEETING_TYPES = (ONLINE, IN_PERSON)
OUTCOMES = (COMPLETED, NO_SHOW)


def check_start_time(start_at: datetime, day_of_week, start, end, now: datetime, tz) -> datetime:
    """Return the slot end when `start_at` is a bookable 30-minute slot of the weekly office hour, else raise 400.

    Bookable = right weekday, one of the 30-minute steps between start and end, in the future and inside the
    14-day booking window (D-29).
    """
    local = start_at.astimezone(tz)
    if local.isoweekday() != day_of_week or not now < start_at < now + office_hours.BOOKING_WINDOW:
        raise InvalidStartTime()
    for begin, finish in office_hours.slots_of_day(local.date(), start, end, tz):
        if begin == start_at:
            return finish
    raise InvalidStartTime()


def _require_status(current, allowed, message):
    if current not in allowed:
        raise AppointmentStateConflict(message)


def confirm(current):
    _require_status(current, (REQUESTED,), "This request is no longer pending.")
    return CONFIRMED


def reject(current):
    _require_status(current, (REQUESTED,), "This request is no longer pending.")
    return REJECTED


def cancel(current, start_at: datetime, now: datetime):
    """Student and advisor alike: a reason is required (checked by the API) and nothing can be cancelled when it
    starts in 30 minutes or less (QM-03)."""
    _require_status(current, ACTIVE_STATUSES, "This appointment is already cancelled, rejected or completed.")
    if not can_cancel(start_at, now):
        raise CancellationWindowClosed()
    return CANCELLED


def mark_outcome(current, outcome, start_at: datetime, now: datetime):
    if outcome not in OUTCOMES:
        raise AppointmentStateConflict("The outcome must be COMPLETED or NO_SHOW.")
    _require_status(current, (CONFIRMED,), "Only confirmed appointments can be completed or marked as no-show.")
    if now < start_at:
        raise AppointmentStateConflict("The outcome can only be set after the start time.")
    return outcome


def end_of(start_at: datetime) -> datetime:
    return start_at + SLOT


__all__ = ["IN_PERSON", "MEETING_TYPES", "ONLINE", "OUTCOMES", "SLOT", "cancel", "check_start_time", "confirm",
           "end_of", "mark_outcome", "reject"]
