"""Errors of the advisor use cases (#128); codes match openapi.yaml."""
from .errors import DomainError


class OfficeHourOverlap(DomainError):
    status_code = 409
    code = "OFFICE_HOUR_OVERLAP"
    default_message = "This time range overlaps an existing office hour."


class OfficeHourHasActiveAppointments(DomainError):
    status_code = 409
    code = "OFFICE_HOUR_HAS_ACTIVE_APPOINTMENTS"
    default_message = "A future appointment uses this office hour. Cancel it first."
