"""Advisor use cases (#128): profile, weekly office hours, my students, free slots (FR-10..FR-13, FR-24).
Response dictionaries use the names of openapi.yaml. Models, errors and matching code are not touched here."""
from django.conf import settings
from django.db import transaction
from django.db.models import ProtectedError
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from ..admin_api.services import advisor_dict, as_uuid
from ..domain import office_hours as rules
from ..domain.advisor_errors import OfficeHourHasActiveAppointments, OfficeHourOverlap
from ..domain.appointment_rules import ACTIVE_STATUSES
from ..domain.errors import Forbidden, NotFound, ValidationFailed
from ..models import AdvisorProfile, Appointment, Interest, OfficeHour, StudentProfile
from ..profile_api import profile_data

ADVISOR, STUDENT = "ADVISOR", "STUDENT"


def _advisor_of(user):
    profile = AdvisorProfile.objects.filter(user=user).select_related("user", "department").first()
    if profile is None:
        raise Forbidden()
    return profile


def _hhmm(value):
    return value.strftime("%H:%M")


def office_hour_dict(item):
    return {
        "id": str(item.id),
        "advisorId": str(item.advisor_id),
        "dayOfWeek": item.day_of_week,
        "startTime": _hhmm(item.start_time),
        "endTime": _hhmm(item.end_time),
        "location": item.location,
    }


# ---------- profile ----------

def get_profile(user):
    return advisor_dict(_advisor_of(user))


@transaction.atomic
def save_profile(user, interest_ids, served_years, bio=None, offers_online=None):
    """Replace interests and served years. Existing student assignments are never changed (FR-11);
    only later matching runs read the new values. Quota is administrator-only and is not touched."""
    advisor = AdvisorProfile.objects.select_for_update().filter(user=user).first()
    if advisor is None:
        raise Forbidden()
    maximum = getattr(settings, "MAX_PROFILE_INTERESTS", 5)
    if len(interest_ids) > maximum:
        raise ValidationFailed(details=[{"field": "interestIds", "message": f"Select at most {maximum} interests."}])
    found = list(Interest.objects.filter(id__in=interest_ids))
    already = set(advisor.interests.values_list("id", flat=True))
    if len(found) != len(set(interest_ids)) or any(not i.active and i.id not in already for i in found):
        raise ValidationFailed(details=[{"field": "interestIds", "message": "Select interests from the active list."}])
    advisor.served_years = sorted(set(served_years))
    if bio is not None:
        advisor.bio = bio.strip()
    if offers_online is not None:
        advisor.offers_online = offers_online
    advisor.save(update_fields=["served_years", "bio", "offers_online"])
    advisor.interests.set(found)
    return advisor_dict(AdvisorProfile.objects.select_related("user", "department").get(pk=advisor.pk))


# ---------- my students ----------

def list_my_students(user):
    advisor = _advisor_of(user)
    students = (StudentProfile.objects.filter(advisor=advisor)
                .select_related("user", "department").prefetch_related("interests")
                .order_by("user__full_name", "user__email"))
    return [profile_data(item) for item in students]       # GPA is information only, never part of a score


# ---------- office hours ----------

def list_office_hours(user):
    advisor = _advisor_of(user)
    return [office_hour_dict(item) for item in OfficeHour.objects.filter(advisor=advisor)]


@transaction.atomic
def create_office_hour(user, day_of_week, start_text, end_text, location=""):
    start = rules.parse_hhmm(start_text, "startTime")
    end = rules.parse_hhmm(end_text, "endTime")
    rules.validate_office_hour(day_of_week, start, end)
    advisor = AdvisorProfile.objects.select_for_update().filter(user=user).first()   # one writer at a time
    if advisor is None:
        raise Forbidden()
    existing = OfficeHour.objects.filter(advisor=advisor).values_list("day_of_week", "start_time", "end_time")
    if rules.overlaps(day_of_week, start, end, existing):
        raise OfficeHourOverlap()
    item = OfficeHour.objects.create(advisor=advisor, day_of_week=day_of_week, start_time=start, end_time=end,
                                     location=(location or "").strip())
    return office_hour_dict(item)


@transaction.atomic
def delete_office_hour(user, office_hour_id):
    advisor = _advisor_of(user)
    item = OfficeHour.objects.select_for_update().filter(id=as_uuid(office_hour_id), advisor=advisor).first()
    if item is None:
        raise NotFound("Office hour not found.")
    busy = Appointment.objects.filter(office_hour=item, status__in=ACTIVE_STATUSES, start_at__gt=timezone.now())
    if busy.exists():
        raise OfficeHourHasActiveAppointments()
    try:
        with transaction.atomic():
            item.delete()
    except ProtectedError:      # past appointments still point at it (history is kept)
        raise OfficeHourHasActiveAppointments("This office hour has appointment history and cannot be deleted.")


# ---------- free slots ----------

def _parse_instant(text, field):
    if text in (None, ""):
        return None
    value = parse_datetime(text)
    if value is None:
        raise ValidationFailed(details=[{"field": field, "message": "Use an ISO 8601 date-time."}])
    return timezone.make_aware(value) if timezone.is_naive(value) else value


def list_available_slots(user, advisor_id, from_text=None, to_text=None):
    """A student sees only their own advisor's free slots; an advisor may look at their own (FR-24)."""
    advisor_uuid = as_uuid(advisor_id)
    role = getattr(user, "role", None)
    if role == STUDENT:
        profile = StudentProfile.objects.filter(user=user).first()
        allowed = profile is not None and profile.advisor_id == advisor_uuid
    elif role == ADVISOR:
        allowed = AdvisorProfile.objects.filter(user=user, id=advisor_uuid).exists()
    else:
        allowed = False
    if not allowed:
        raise Forbidden()
    start, end = rules.clamp_window(timezone.now(), _parse_instant(from_text, "from"), _parse_instant(to_text, "to"))
    taken = set(Appointment.objects.filter(advisor_id=advisor_uuid, status__in=ACTIVE_STATUSES,
                                           start_at__gte=start, start_at__lt=end).values_list("start_at", flat=True))
    items = OfficeHour.objects.filter(advisor_id=advisor_uuid)
    plan = [(i.id, i.day_of_week, i.start_time, i.end_time, i.location) for i in items]
    return [
        {"officeHourId": s["officeHourId"], "startAt": s["startAt"].isoformat(), "endAt": s["endAt"].isoformat(),
         "location": s["location"]}
        for s in rules.free_slots(plan, start, end, taken, timezone.get_current_timezone())
    ]
