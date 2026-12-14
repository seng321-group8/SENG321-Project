"""One error body for the whole API, exactly as in openapi.yaml (NFR-06):
    {"code": "SLOT_ALREADY_BOOKED", "message": "...", "details": [{"field": "...", "message": "..."}]}
`details` is present only when there is something to say.
Registered in settings: REST_FRAMEWORK["EXCEPTION_HANDLER"].

Every module raises DomainError subclasses (see domain/errors.py); DRF's own exceptions are mapped here."""
from django.http import Http404
from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.views import exception_handler

from .domain.errors import DomainError


def _body(code, message, details=None):
    body = {"code": code, "message": message}
    if details:
        body["details"] = details
    return body


def _flatten(data, prefix=""):
    """DRF validation errors -> [{"field", "message"}]"""
    if isinstance(data, dict):
        out = []
        for key, value in data.items():
            out += _flatten(value, f"{prefix}.{key}" if prefix else str(key))
        return out
    if isinstance(data, (list, tuple)):
        out = []
        for item in data:
            out += _flatten(item, prefix) if isinstance(item, (dict, list, tuple)) else [{"field": prefix, "message": str(item)}]
        return out
    return [{"field": prefix, "message": str(data)}]


def api_exception_handler(exc, context):
    if isinstance(exc, DomainError):
        return Response(_body(exc.code.upper(), exc.message, exc.details), status=exc.status_code)
    if isinstance(exc, Http404):
        exc = exceptions.NotFound()
    response = exception_handler(exc, context)
    if response is None:
        return None
    if isinstance(exc, exceptions.ValidationError):
        response.data = _body("VALIDATION_ERROR", "The request could not be validated.", _flatten(exc.detail))
    elif isinstance(exc, (exceptions.NotAuthenticated, exceptions.AuthenticationFailed)):
        response.data = _body("UNAUTHORIZED", "Authentication is required.")
    elif isinstance(exc, exceptions.PermissionDenied):
        response.data = _body("FORBIDDEN", "You are not allowed to access this resource.")
    elif isinstance(exc, exceptions.NotFound):
        response.data = _body("NOT_FOUND", "Resource not found.")
    elif isinstance(exc, exceptions.Throttled):
        response.data = _body("TOO_MANY_REQUESTS", "Too many attempts. Try again later.")
    elif isinstance(exc, exceptions.ParseError):
        response.data = _body("VALIDATION_ERROR", "Malformed request body.")
    else:
        response.data = _body("ERROR", str(getattr(exc, "detail", "Request failed.")))
    return response
