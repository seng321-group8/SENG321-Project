"""Errors of the Google Calendar use cases (#170); codes match openapi.yaml."""
from .errors import DomainError


class GoogleAlreadyConnected(DomainError):
    status_code = 409
    code = "GOOGLE_ALREADY_CONNECTED"
    default_message = "Google Calendar is already connected."


class GoogleNotConfigured(DomainError):
    """Deployment problem (no OAuth client in the environment), not a user mistake. Not in openapi.yaml."""
    status_code = 503
    code = "GOOGLE_NOT_CONFIGURED"
    default_message = "Google Calendar is not configured on this server."
