"""Errors of the appointment API (#90); codes and messages match openapi.yaml."""
from .errors import ActiveAppointmentExists, DomainError, MeetingLinkRequired


class InvalidStartTime(DomainError):
    status_code = 400
    code = "INVALID_START_TIME"
    default_message = ("startAt is not a free 30-minute slot of this office hour "
                       "(wrong day or time, in the past, or beyond the booking window).")


class OnlineNotOffered(DomainError):
    status_code = 400
    code = "ONLINE_NOT_OFFERED"
    default_message = "This advisor does not offer online meetings."


class SlotAlreadyBooked(DomainError):
    status_code = 409
    code = "SLOT_ALREADY_BOOKED"
    default_message = "An appointment has already been requested for this slot."


class OneActiveAppointment(ActiveAppointmentExists):
    default_message = "You can have at most 1 active appointment at a time."


class AppointmentStateConflict(DomainError):
    status_code = 409
    code = "APPOINTMENT_STATE_CONFLICT"
    default_message = "This appointment is not in a state that allows this action."


class AppointmentNotConfirmed(DomainError):
    status_code = 409
    code = "APPOINTMENT_NOT_CONFIRMED"
    default_message = "A calendar file is only available for confirmed appointments."


class MeetingLinkNeeded(MeetingLinkRequired):
    default_message = "Google Calendar is not connected; you must enter a meeting link."
