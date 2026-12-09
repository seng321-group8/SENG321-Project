"""Advisor profile and office-hour use cases (#128)."""
from django.core.exceptions import ObjectDoesNotExist
from django.db import IntegrityError, transaction
from django.utils import timezone

from .domain.advisor_profile import validate_profile
from .domain.appointment_rules import ACTIVE_STATUSES
from .domain.errors import (
    ActorNotAllowed, InvalidAdvisorProfile, NotFound, OfficeHourOverlap, SlotHasAppointments,
)
from .domain.office_hours import find_overlaps, split_into_slots
from .models import AdvisorProfile, Appointment, Keyword, OfficeHourSlot


def _advisor_of(user) -> AdvisorProfile:
    try:
        return user.advisor_profile
    except ObjectDoesNotExist:
        raise ActorNotAllowed("Bu işlem yalnızca danışmanlar içindir.")


def get_profile(user) -> AdvisorProfile:
    return _advisor_of(user)


def update_profile(user, *, bio, interest_ids, served_years, offers_online) -> AdvisorProfile:
    """Replaces the advisor's profile. Deliberately does NOT touch StudentProfile.advisor: existing
    student assignments stay as they are; only future matching runs see the new profile."""
    data = validate_profile(bio, interest_ids, served_years, offers_online)
    advisor_pk = _advisor_of(user).pk
    with transaction.atomic():
        advisor = AdvisorProfile.objects.select_for_update().get(pk=advisor_pk)
        keywords = list(Keyword.objects.filter(id__in=data.interest_ids, is_active=True))
        if len(keywords) != len(data.interest_ids):
            raise InvalidAdvisorProfile("Seçilen ilgi alanlarından biri bulunamadı veya pasif.")
        advisor.bio = data.bio
        advisor.served_years = list(data.served_years)
        advisor.offers_online = data.offers_online
        advisor.save(update_fields=["bio", "served_years", "offers_online"])
        advisor.keywords.set(keywords)
        return advisor


def list_office_hours(user):
    """The advisor's own upcoming slots; `booked` tells whether an active appointment holds it."""
    advisor = _advisor_of(user)
    booked = set(Appointment.objects.filter(slot__advisor=advisor, status__in=ACTIVE_STATUSES)
                 .values_list("slot_id", flat=True))
    slots = OfficeHourSlot.objects.filter(advisor=advisor, start__gt=timezone.now()).order_by("start")
    return [(s, s.id in booked) for s in slots]


def create_office_hours(user, start, end):
    """Creates 30-minute slots for [start, end). Any overlap with the advisor's existing slots -> 409."""
    advisor_pk = _advisor_of(user).pk
    new = split_into_slots(start, end, timezone.now())
    with transaction.atomic():
        advisor = AdvisorProfile.objects.select_for_update().get(pk=advisor_pk)   # serialise this advisor's changes
        existing = OfficeHourSlot.objects.filter(advisor=advisor, start__lt=new[-1][1], end__gt=new[0][0])
        clash = find_overlaps(new, [(e.start, e.end) for e in existing])
        if clash:
            raise OfficeHourOverlap(f"{len(clash)} dilim mevcut ofis saatleriyle çakışıyor. Hiçbiri eklenmedi.")
        try:
            with transaction.atomic():
                return OfficeHourSlot.objects.bulk_create(
                    [OfficeHourSlot(advisor=advisor, start=a, end=b) for a, b in new])
        except IntegrityError:    # unique (advisor, start): a concurrent request created the same slot
            raise OfficeHourOverlap()


def delete_office_hour(user, slot_id) -> None:
    advisor = _advisor_of(user)
    with transaction.atomic():
        try:
            slot = OfficeHourSlot.objects.select_for_update().get(pk=slot_id, advisor=advisor)
        except OfficeHourSlot.DoesNotExist:
            raise NotFound("Ofis saati bulunamadı.")
        if Appointment.objects.filter(slot=slot).exists():
            raise SlotHasAppointments()
        slot.delete()
