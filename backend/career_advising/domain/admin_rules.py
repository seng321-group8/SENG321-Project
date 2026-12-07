"""Administration rules (FR-07..FR-09). Pure Python: no Django imports."""
import re

from .admin_errors import QuotaBelowStudentCount
from .auth_rules import DOMAIN, STUDENT_EMAIL_RE, normalize_email
from .errors import AdvisorSelfRegistrationNotAllowed, EmailDomainNotAllowed, ValidationFailed

DEFAULT_QUOTA = 20                           # D-17
ADVISOR_EMAIL_RE = re.compile(r"^[a-z]+(\.[a-z]+)+@ankarabilim\.edu\.tr$")
MIN_INTEREST_NAME, MAX_INTEREST_NAME = 2, 50


def check_advisor_email(email):
    email = normalize_email(email)
    local, _, domain = email.rpartition("@")
    if not local or domain != DOMAIN:
        raise EmailDomainNotAllowed()
    if not ADVISOR_EMAIL_RE.match(email):
        raise ValidationFailed(details=[{"field": "email", "message": "Use name.surname@ankarabilim.edu.tr."}])
    return email


def check_new_advisor_email_is_not_student(email):
    """A student-number address can never become an advisor (D-14)."""
    if STUDENT_EMAIL_RE.match(normalize_email(email)):
        raise AdvisorSelfRegistrationNotAllowed("A student address cannot be used for an advisor account.")


def validate_quota(quota, current_students=0):
    """Quota must be a whole number >= 1 and never below the advisor's current student count (D-17)."""
    if isinstance(quota, bool) or not isinstance(quota, int) or quota < 1:
        raise ValidationFailed(details=[{"field": "quota", "message": "The quota must be a whole number of at least 1."}])
    if quota < current_students:
        raise QuotaBelowStudentCount()
    return quota


def normalize_interest_name(name):
    name = " ".join((name or "").split())
    if not (MIN_INTEREST_NAME <= len(name) <= MAX_INTEREST_NAME):
        raise ValidationFailed(details=[{"field": "name", "message": f"The name must be {MIN_INTEREST_NAME}-{MAX_INTEREST_NAME} characters."}])
    return name


def interest_name_key(name):
    """Names are unique case-insensitively (FR-09)."""
    return normalize_interest_name(name).casefold()
