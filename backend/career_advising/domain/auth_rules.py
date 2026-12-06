"""Registration rules (FR-01, FR-02, D-14). Pure Python: no Django imports.

Role is derived from the e-mail format:
  student  s + 9 digits   -> may self-register (STUDENT)
  advisor  first.last     -> created by an administrator only
"""
import re

from .errors import (
    AdvisorSelfRegistrationNotAllowed,
    EmailDomainNotAllowed,
    StudentEmailFormatInvalid,
    ValidationFailed,
)

STUDENT, ADVISOR, ADMIN = "STUDENT", "ADVISOR", "ADMIN"
ROLES = (STUDENT, ADVISOR, ADMIN)

DOMAIN = "ankarabilim.edu.tr"
STUDENT_EMAIL_RE = re.compile(r"^s[0-9]{9}@ankarabilim\.edu\.tr$")
_ADVISOR_LOCAL_RE = re.compile(r"^[a-z]+\.[a-z]+$")  # first.last or f.last

MIN_PASSWORD, MAX_PASSWORD = 8, 128
MIN_NAME, MAX_NAME = 2, 100


def normalize_email(email):
    return (email or "").strip().lower()


def check_registration_email(email):
    """Return the normalized address, or raise the matching 400 error from openapi.yaml."""
    email = normalize_email(email)
    local, _, domain = email.rpartition("@")
    if not local or domain != DOMAIN:
        raise EmailDomainNotAllowed()
    if STUDENT_EMAIL_RE.match(email):
        return email
    if _ADVISOR_LOCAL_RE.match(local):
        raise AdvisorSelfRegistrationNotAllowed()
    raise StudentEmailFormatInvalid()


def student_no_from_email(email):
    """s230205030@ankarabilim.edu.tr -> '230205030' (9 digits)."""
    email = normalize_email(email)
    if not STUDENT_EMAIL_RE.match(email):
        return None
    return email.split("@", 1)[0][1:]


def validate_password(password):
    if not isinstance(password, str) or len(password) < MIN_PASSWORD:
        raise ValidationFailed(details=[{"field": "password",
                                         "message": f"The password must be at least {MIN_PASSWORD} characters."}])
    if len(password) > MAX_PASSWORD:
        raise ValidationFailed(details=[{"field": "password",
                                         "message": f"The password must be at most {MAX_PASSWORD} characters."}])
    return password


def validate_full_name(full_name):
    name = (full_name or "").strip()
    if len(name) < MIN_NAME or len(name) > MAX_NAME:
        raise ValidationFailed(details=[{"field": "fullName",
                                         "message": f"The name must be {MIN_NAME}-{MAX_NAME} characters."}])
    return name
