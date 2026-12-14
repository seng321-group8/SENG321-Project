"""Errors of the administration and matching use cases (#89, #129); codes match openapi.yaml."""
from .errors import DomainError


class QuotaBelowStudentCount(DomainError):
    status_code = 409
    code = "QUOTA_BELOW_STUDENT_COUNT"
    default_message = "Quota cannot be lower than the advisor's current student count."


class InterestAlreadyExists(DomainError):
    status_code = 409
    code = "INTEREST_ALREADY_EXISTS"
    default_message = "This interest already exists."


class MatchingRunInProgress(DomainError):
    status_code = 409
    code = "MATCHING_RUN_IN_PROGRESS"
    default_message = "A matching run is already in progress."


class NotMatchedYet(DomainError):
    status_code = 404
    code = "NOT_MATCHED_YET"
    default_message = "You have not been matched yet. The next assignment run is on Sunday at 22:00."
