"""Domain models (#86). Names and fields follow docs/architecture/class-diagram.md and openapi.yaml v0.5.0.

Every primary key is a UUID. The user table (roles) is career_advising.accounts.models.User.
Business rules that need more than one row (overlapping office hours, 30-minute lock, quota) live in the
services; the constraints here are the database's last line of defence under concurrent requests (NFR-03).
"""
import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower
from django.utils import timezone

from .domain.appointment_rules import (
    ACTIVE_STATUSES,
    CANCELLED,
    COMPLETED,
    CONFIRMED,
    NO_SHOW,
    REJECTED,
    REQUESTED,
)

DEFAULT_QUOTA = 20                  # D-17
ONLINE, IN_PERSON = "online", "in_person"          # values of openapi.yaml MeetingType
PENDING, APPROVED = "PENDING", "APPROVED"          # REJECTED is shared with the appointment status
RUNNING, FINISHED, FAILED = "RUNNING", "COMPLETED", "FAILED"


class Department(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Interest(models.Model):
    """Managed by the administrator; students and advisors can only pick from this list (D-25).
    A deactivated interest cannot be newly selected but stays on existing profiles and still counts in matching."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=50)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(Lower("name"), name="uniq_interest_name_ci")]

    def __str__(self):
        return self.name


class StudentProfile(models.Model):
    """Created when the student saves the profile (#88). `studentNo` comes from the user's e-mail."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="student_profile")
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="+")
    year = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(4)])
    gpa = models.DecimalField(max_digits=3, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(4)])
    interests = models.ManyToManyField(Interest, blank=True, related_name="+")
    advisor = models.ForeignKey("AdvisorProfile", null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="students")
    cv_file = models.FileField(upload_to="cv/", null=True, blank=True)
    cv_file_name = models.CharField(max_length=255, blank=True)
    cv_size_bytes = models.PositiveIntegerField(null=True, blank=True)
    cv_uploaded_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(name="student_year_1_4", condition=Q(year__gte=1, year__lte=4)),
            models.CheckConstraint(name="student_gpa_0_4", condition=Q(gpa__gte=0, gpa__lte=4)),
        ]

    @property
    def match_status(self):
        return "matched" if self.advisor_id else "waiting"

    @property
    def has_cv(self):
        return bool(self.cv_file)

    def __str__(self):
        return self.user.get_full_name() or self.user.email


class AdvisorProfile(models.Model):
    """Created by the administrator together with the account (D-14)."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="advisor_profile")
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="+")
    interests = models.ManyToManyField(Interest, blank=True, related_name="+")
    served_years = models.JSONField(default=list, blank=True, help_text="Years served, for example [1, 2, 3, 4]")
    bio = models.TextField(blank=True)
    offers_online = models.BooleanField(default=False)
    quota = models.PositiveSmallIntegerField(default=DEFAULT_QUOTA, validators=[MinValueValidator(1)])
    google_calendar_connected = models.BooleanField(default=False)

    class Meta:
        constraints = [models.CheckConstraint(name="advisor_quota_min_1", condition=Q(quota__gte=1))]

    @property
    def student_count(self):
        return self.students.count()

    def __str__(self):
        return self.user.get_full_name() or self.user.email


class GoogleCalendarConnection(models.Model):
    """An advisor's Google authorization (FR-34, #170). The refresh token is stored encrypted
    (google_calendar/crypto.py); the row is deleted when the advisor disconnects."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    advisor = models.OneToOneField(AdvisorProfile, on_delete=models.CASCADE, related_name="google_connection")
    google_email = models.EmailField(blank=True)
    refresh_token = models.TextField()
    connected_at = models.DateTimeField(default=timezone.now)


class OfficeHour(models.Model):
    """A weekly recurring rule (Europe/Istanbul time). Free 30-minute slots are computed from it and are not stored."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    advisor = models.ForeignKey(AdvisorProfile, on_delete=models.CASCADE, related_name="office_hours")
    day_of_week = models.PositiveSmallIntegerField(help_text="ISO weekday: 1 = Monday ... 7 = Sunday")
    start_time = models.TimeField()
    end_time = models.TimeField()
    location = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["day_of_week", "start_time"]
        constraints = [
            models.CheckConstraint(name="office_hour_day_1_7", condition=Q(day_of_week__gte=1, day_of_week__lte=7)),
            models.CheckConstraint(name="office_hour_end_after_start", condition=Q(end_time__gt=F("start_time"))),
        ]


class Appointment(models.Model):
    STATUSES = [(s, s) for s in (REQUESTED, CONFIRMED, REJECTED, CANCELLED, COMPLETED, NO_SHOW)]
    MEETING_TYPES = [(ONLINE, "Online"), (IN_PERSON, "In person")]
    LINK_SOURCES = [("google_meet", "Google Meet"), ("manual", "Manual")]
    CANCELLED_BY_CHOICES = [("student", "student"), ("advisor", "advisor")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name="appointments")
    advisor = models.ForeignKey(AdvisorProfile, on_delete=models.CASCADE, related_name="appointments")
    office_hour = models.ForeignKey(OfficeHour, on_delete=models.PROTECT, related_name="appointments")
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    meeting_type = models.CharField(max_length=10, choices=MEETING_TYPES)
    status = models.CharField(max_length=10, choices=STATUSES, default=REQUESTED)
    location = models.CharField(max_length=200, blank=True)
    meeting_link = models.URLField(blank=True)
    meeting_link_source = models.CharField(max_length=12, choices=LINK_SOURCES, blank=True)
    note = models.TextField(blank=True)
    cancelled_by = models.CharField(max_length=10, choices=CANCELLED_BY_CHOICES, blank=True)
    cancellation_reason = models.TextField(blank=True)
    rejection_reason = models.TextField(blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    calendar_event_id = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["start_at"]
        constraints = [
            models.CheckConstraint(name="appointment_end_after_start", condition=Q(end_at__gt=F("start_at"))),
            # The database decides the 409 cases, even for two simultaneous requests (FR-26, NFR-03):
            models.UniqueConstraint(fields=["advisor", "start_at"], condition=Q(status__in=list(ACTIVE_STATUSES)),
                                    name="uniq_active_appointment_per_slot"),
            models.UniqueConstraint(fields=["student"], condition=Q(status__in=list(ACTIVE_STATUSES)),
                                    name="uniq_active_appointment_per_student"),
        ]


class AdvisorChangeRequest(models.Model):
    REASONS = [("time_conflict", "Time conflict"), ("field_mismatch", "Field mismatch"),
               ("communication_issue", "Communication issue"), ("year_change", "Year change"), ("other", "Other")]
    STATUSES = [(PENDING, PENDING), (APPROVED, APPROVED), (REJECTED, REJECTED)]
    OUTCOMES = [("reassigned", "Reassigned"), ("kept_current_advisor", "Kept current advisor")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name="change_requests")
    current_advisor = models.ForeignKey(AdvisorProfile, on_delete=models.PROTECT, related_name="+")
    new_advisor = models.ForeignKey(AdvisorProfile, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    reason = models.CharField(max_length=20, choices=REASONS)
    explanation = models.TextField(help_text="At least 20 characters (D-21); visible to the student and administrators only")
    status = models.CharField(max_length=10, choices=STATUSES, default=PENDING)
    outcome = models.CharField(max_length=24, choices=OUTCOMES, blank=True)
    decision_note = models.TextField(blank=True)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["student"], condition=Q(status=PENDING), name="uniq_pending_change_request"),
        ]


class MatchingRun(models.Model):
    TRIGGERS = [("scheduled", "Scheduled"), ("manual", "Manual"), ("change_request", "Change request")]
    STATUSES = [(RUNNING, RUNNING), (FINISHED, FINISHED), (FAILED, FAILED)]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    trigger = models.CharField(max_length=14, choices=TRIGGERS)
    triggered_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name="+")
    change_request = models.ForeignKey(AdvisorChangeRequest, null=True, blank=True, on_delete=models.SET_NULL,
                                       related_name="matching_runs")
    status = models.CharField(max_length=10, choices=STATUSES, default=RUNNING)
    seed = models.IntegerField(null=True, blank=True, help_text="Random seed for round-3 ties (fixed in tests)")
    started_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True, blank=True)
    processed_count = models.PositiveIntegerField(default=0)
    assigned_count = models.PositiveIntegerField(default=0)
    waiting_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-started_at"]
        constraints = [
            # Only one run at a time (NFR-02): a second RUNNING row is rejected by the database.
            models.UniqueConstraint(fields=["status"], condition=Q(status=RUNNING), name="uniq_single_running_run"),
        ]


class MatchingResult(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    run = models.ForeignKey(MatchingRun, on_delete=models.CASCADE, related_name="results")
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name="matching_results")
    advisor = models.ForeignKey(AdvisorProfile, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    round = models.PositiveSmallIntegerField(null=True, blank=True)
    score = models.PositiveSmallIntegerField(null=True, blank=True)
    same_department = models.BooleanField(default=False)
    serves_student_year = models.BooleanField(default=False)
    shared_interests = models.ManyToManyField(Interest, blank=True, related_name="+")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["run", "student"], name="uniq_result_per_run_and_student")]
