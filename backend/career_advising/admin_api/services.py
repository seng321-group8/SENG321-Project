"""Administrator use cases (#129): advisor accounts and quotas (FR-07, FR-08), interests (FR-09),
waiting students and matching runs (FR-14..FR-19). Response dictionaries use the names of openapi.yaml."""
import secrets
import uuid
from functools import partial

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.utils import timezone

from .. import matching_service
from ..accounts.authentication import token_secret
from ..domain import auth_rules, matching_batch, tokens
from ..domain.admin_errors import InterestAlreadyExists
from ..domain.admin_rules import (
    DEFAULT_QUOTA,
    check_advisor_email,
    check_new_advisor_email_is_not_student,
    normalize_interest_name,
    validate_quota,
)
from ..domain.errors import EmailAlreadyRegistered, NotFound, ValidationFailed
from ..models import AdvisorProfile, Department, Interest, MatchingRun, StudentProfile


def as_uuid(value):
    """A path id that is not a UUID can never exist: answer 404 like any unknown id."""
    try:
        return uuid.UUID(str(value))
    except ValueError:
        raise NotFound("Resource not found.")


def _iso(value):
    return timezone.localtime(value).isoformat() if value else None


# ---------- presentation (names exactly as in openapi.yaml) ----------

def interest_dict(interest):
    return {"id": str(interest.id), "name": interest.name, "active": interest.active}


def department_dict(department):
    return {"id": str(department.id), "name": department.name}


def advisor_dict(profile, student_count=None):
    count = profile.student_count if student_count is None else student_count
    return {
        "id": str(profile.id),
        "fullName": profile.user.get_full_name(),
        "email": profile.user.email,
        "status": "ACTIVE" if profile.user.email_verified else "PENDING_VERIFICATION",
        "department": department_dict(profile.department),
        "interests": [interest_dict(i) for i in profile.interests.all()],
        "servedYears": sorted(profile.served_years or []),
        "bio": profile.bio or None,
        "offersOnline": profile.offers_online,
        "quota": profile.quota,
        "studentCount": count,
        "googleCalendarConnected": profile.google_calendar_connected,
    }


def waiting_student_dict(profile, next_run):
    # GPA is returned only to the student and their advisor, never to the administrator (openapi.yaml StudentProfile)
    return {
        "studentId": str(profile.id),
        "studentNo": profile.user.student_no,
        "fullName": profile.user.get_full_name(),
        "year": profile.year,
        "department": department_dict(profile.department),
        "interests": [interest_dict(i) for i in profile.interests.all()],
        "matchStatus": profile.match_status,
        "advisorId": str(profile.advisor_id) if profile.advisor_id else None,
        "nextAssignmentAt": _iso(next_run),
        "hasCv": profile.has_cv,
    }


def run_dict(run):
    return {
        "id": str(run.id),
        "trigger": run.trigger,
        "triggeredBy": str(run.triggered_by_id) if run.triggered_by_id else None,
        "changeRequestId": str(run.change_request_id) if run.change_request_id else None,
        "status": run.status,
        "startedAt": _iso(run.started_at),
        "finishedAt": _iso(run.finished_at),
        "processedCount": run.processed_count,
        "assignedCount": run.assigned_count,
        "waitingCount": run.waiting_count,
    }


# ---------- advisors ----------

def _advisors():
    return (AdvisorProfile.objects.select_related("user", "department").prefetch_related("interests")
            .annotate(n_students=Count("students")).order_by("user__full_name", "user__email"))


def list_advisors():
    return [advisor_dict(a, a.n_students) for a in _advisors()]


def _send_advisor_invitation(user_id, temporary_password):
    user = get_user_model().objects.get(pk=user_id)
    token = tokens.make_verification_token(
        user.id, token_secret(), getattr(settings, "VERIFICATION_TOKEN_TTL_SECONDS", 24 * 3600))
    base = getattr(settings, "FRONTEND_URL", "http://localhost:5173").rstrip("/")
    send_mail(
        subject="Your advisor account",
        message=(f"Hello {user.get_full_name()},\n\nAn administrator created an advisor account for you.\n"
                 f"1. Open this link to verify your e-mail address (valid for 24 hours):\n{base}/verify-email?token={token}\n"
                 f"2. Sign in with this e-mail address and the temporary password: {temporary_password}\n"),
        from_email=None,
        recipient_list=[user.email],
    )


def create_advisor_account(email, full_name, department_id, quota=None):
    """FR-07, FR-08, D-14. The advisor receives a verification link and a temporary password by e-mail."""
    check_new_advisor_email_is_not_student(email)
    email = check_advisor_email(email)
    full_name = auth_rules.validate_full_name(full_name)
    quota = validate_quota(DEFAULT_QUOTA if quota is None else quota)
    department = Department.objects.filter(pk=department_id).first()
    if department is None:
        raise ValidationFailed(details=[{"field": "departmentId", "message": "Unknown department."}])
    User = get_user_model()
    if User.objects.filter(email=email).exists():
        raise EmailAlreadyRegistered()
    temporary_password = secrets.token_urlsafe(12)
    try:
        with transaction.atomic():
            user = User(username=email, email=email, full_name=full_name, role=auth_rules.ADVISOR,
                        email_verified=False)
            user.set_password(temporary_password)
            user.save()
            profile = AdvisorProfile.objects.create(user=user, department=department, quota=quota)
    except IntegrityError:                    # a concurrent request created the same address
        raise EmailAlreadyRegistered()
    transaction.on_commit(partial(_send_advisor_invitation, user.pk, temporary_password))
    return advisor_dict(profile, 0)


def update_advisor_quota(advisor_id, quota):
    """FR-08, D-17: never below the advisor's current number of students (409)."""
    advisor_id = as_uuid(advisor_id)
    with transaction.atomic():
        profile = AdvisorProfile.objects.select_for_update(of=("self",)).select_related("user", "department").filter(
            pk=advisor_id).first()
        if profile is None:
            raise NotFound("Advisor not found.")
        count = profile.students.count()
        profile.quota = validate_quota(quota, count)
        profile.save(update_fields=["quota"])
    return advisor_dict(profile, count)


# ---------- interests ----------

def _name_taken(name, exclude_id=None):
    others = Interest.objects.filter(name__iexact=name)
    if exclude_id is not None:
        others = others.exclude(pk=exclude_id)
    return others.exists()


def create_interest(name):
    """FR-09: names are unique ignoring case."""
    name = normalize_interest_name(name)
    if _name_taken(name):
        raise InterestAlreadyExists()
    try:
        with transaction.atomic():
            interest = Interest.objects.create(name=name)
    except IntegrityError:
        raise InterestAlreadyExists()
    return interest_dict(interest)


def update_interest(interest_id, name=None, active=None):
    """Rename and/or deactivate/reactivate. A deactivated interest stays on existing profiles (D-25)."""
    interest_id = as_uuid(interest_id)
    with transaction.atomic():
        interest = Interest.objects.select_for_update().filter(pk=interest_id).first()
        if interest is None:
            raise NotFound("Interest not found.")
        if name is not None:
            name = normalize_interest_name(name)
            if _name_taken(name, exclude_id=interest.id):
                raise InterestAlreadyExists()
            interest.name = name
        if active is not None:
            interest.active = active
        try:
            with transaction.atomic():
                interest.save()
        except IntegrityError:
            raise InterestAlreadyExists()
    return interest_dict(interest)


# ---------- waiting students and matching runs ----------

def list_waiting_students():
    next_run = matching_batch.next_scheduled_run(timezone.now())
    waiting = (StudentProfile.objects.filter(advisor__isnull=True).select_related("user", "department")
               .prefetch_related("interests").order_by("user__date_joined", "id"))
    return [waiting_student_dict(p, next_run) for p in waiting]


def list_matching_runs(limit=20):
    return [run_dict(r) for r in MatchingRun.objects.all()[:limit]]


def run_matching_now(admin_user):
    """runMatchingNow: 202 with the new RUNNING run; the batch runs in the background (poll listMatchingRuns)."""
    run = matching_service.start_run("manual", triggered_by=admin_user)
    transaction.on_commit(partial(matching_service.dispatch_run, run.id))
    return run_dict(run)
