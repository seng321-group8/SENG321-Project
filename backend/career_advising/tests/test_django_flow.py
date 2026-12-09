"""Integration tests for the Django layer. Run inside your Django project:  python manage.py test career_advising
They are skipped automatically when Django is not installed (the pure-domain tests still run)."""
import unittest

try:
    import django  # noqa: F401
    from django.conf import settings
    if not settings.configured:
        raise ImportError
except ImportError:
    raise unittest.SkipTest("Django project not configured; run via `manage.py test`")

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.utils import timezone

from career_advising import advisor_service, matching_service
from career_advising import appointment_service as svc
from career_advising.domain import errors as E
from career_advising.models import AdvisorProfile, Department, Keyword, OfficeHourSlot, StudentProfile

User = get_user_model()


def mk_user(name, email):
    return User.objects.create_user(username=name, email=email, password="x", first_name=name)


def next_aligned(days=1, hour=14):
    d = (timezone.now() + timedelta(days=days)).astimezone(timezone.get_current_timezone())
    return d.replace(hour=hour, minute=0, second=0, microsecond=0)


class Base(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name="Yazılım Mühendisliği")
        self.kw = [Keyword.objects.create(name=n) for n in ("CV", "Staj", "Mülakat")]
        self.advisor = AdvisorProfile.objects.create(user=mk_user("ayse", "ayse.yilmaz@ankarabilim.edu.tr"),
                                                     department=self.dept, served_years=[3], offers_online=True)
        self.advisor.keywords.set(self.kw[:2])
        self.student_user = mk_user("ali", "s200101001@ankarabilim.edu.tr")
        self.student = StudentProfile.objects.create(user=self.student_user, class_year=3, department=self.dept, gpa="3.10")
        self.student.keywords.set([self.kw[0]])
        start = next_aligned()
        self.slot = OfficeHourSlot.objects.create(advisor=self.advisor, start=start, end=start + timedelta(minutes=30))

    def match(self):
        return matching_service.run_matching(self.student_user)


class AppointmentFlowTests(Base):
    def test_default_quota_is_20(self):
        self.assertEqual(AdvisorProfile.objects.create(user=mk_user("x", "x.y@ankarabilim.edu.tr")).quota, 20)

    def test_matching_assigns_advisor(self):
        self.assertTrue(self.match().matched)
        self.student.refresh_from_db()
        self.assertEqual(self.student.advisor_id, self.advisor.id)

    def test_unmatched_student_cannot_book(self):
        with self.assertRaises(E.NotYourAdvisor):
            svc.request_appointment(self.student_user, self.slot.id, "in_person")

    def test_request_locks_slot_second_student_gets_409(self):
        self.match()
        with self.captureOnCommitCallbacks(execute=True):
            svc.request_appointment(self.student_user, self.slot.id, "in_person")
        self.assertEqual(len(mail.outbox), 1)                 # advisor notified, no .ics yet
        self.assertEqual(len(mail.outbox[0].attachments), 0)
        other = StudentProfile.objects.create(user=mk_user("veli", "s200101002@ankarabilim.edu.tr"), class_year=3,
                                              department=self.dept, gpa="2.50", advisor=self.advisor)
        with self.assertRaises(E.SlotUnavailable):
            svc.request_appointment(other.user, self.slot.id, "in_person")

    def test_one_active_appointment_per_student(self):
        self.match()
        svc.request_appointment(self.student_user, self.slot.id, "in_person")
        start = self.slot.start + timedelta(days=1)
        slot2 = OfficeHourSlot.objects.create(advisor=self.advisor, start=start, end=start + timedelta(minutes=30))
        with self.assertRaises(E.ActiveAppointmentExists):
            svc.request_appointment(self.student_user, slot2.id, "in_person")

    def test_online_needs_advisor_preference(self):
        self.match()
        self.advisor.offers_online = False
        self.advisor.save()
        with self.assertRaises(E.OnlineNotOffered):
            svc.request_appointment(self.student_user, self.slot.id, "online")

    def test_approve_online_needs_link_then_sends_ics_to_both(self):
        self.match()
        appt = svc.request_appointment(self.student_user, self.slot.id, "online")
        with self.assertRaises(E.MeetingLinkRequired):
            svc.approve(self.advisor.user, appt.id)
        with self.captureOnCommitCallbacks(execute=True):
            svc.approve(self.advisor.user, appt.id, "https://meet.google.com/abc-defg-hij")
        approval = [m for m in mail.outbox if "onaylandı" in m.subject]
        self.assertEqual(len(approval), 2)
        for m in approval:
            self.assertEqual(m.attachments[0].get_content_type(), "text/calendar")

    def test_cancel_requires_reason_and_frees_slot(self):
        self.match()
        appt = svc.request_appointment(self.student_user, self.slot.id, "in_person")
        with self.assertRaises(E.ReasonRequired):
            svc.cancel(self.student_user, appt.id, "  ")
        svc.cancel(self.student_user, appt.id, "Sınavım var")
        self.assertEqual(list(svc.list_open_slots(self.student_user)), [self.slot])

    def test_cancel_inside_30_minute_window_is_409(self):
        self.match()
        start = timezone.now() + timedelta(minutes=20)
        slot = OfficeHourSlot.objects.create(advisor=self.advisor, start=start, end=start + timedelta(minutes=30))
        appt = svc.request_appointment(self.student_user, slot.id, "in_person")
        for actor in (self.student_user, self.advisor.user):
            with self.assertRaises(E.CancellationWindowClosed):
                svc.cancel(actor, appt.id, "Gelemeyeceğim")


class AdvisorProfileAndOfficeHoursTests(Base):
    def test_profile_update_does_not_change_existing_assignments(self):
        self.match()
        advisor_service.update_profile(self.advisor.user, bio="Yeni yazı", interest_ids=[self.kw[2].id],
                                       served_years=[1], offers_online=False)
        self.student.refresh_from_db()
        self.assertEqual(self.student.advisor_id, self.advisor.id)
        self.advisor.refresh_from_db()
        self.assertEqual((self.advisor.bio, self.advisor.served_years, self.advisor.offers_online), ("Yeni yazı", [1], False))

    def test_profile_validation(self):
        with self.assertRaises(E.InvalidAdvisorProfile):
            advisor_service.update_profile(self.advisor.user, bio="", interest_ids=[], served_years=[3], offers_online=True)
        with self.assertRaises(E.InvalidAdvisorProfile):
            advisor_service.update_profile(self.advisor.user, bio="", interest_ids=[9999], served_years=[3], offers_online=True)

    def test_student_cannot_use_advisor_endpoints(self):
        with self.assertRaises(E.ActorNotAllowed):
            advisor_service.get_profile(self.student_user)

    def test_office_hours_are_split_and_overlap_is_409(self):
        start = next_aligned(days=2)
        slots = advisor_service.create_office_hours(self.advisor.user, start, start + timedelta(hours=1))
        self.assertEqual(len(slots), 2)
        with self.assertRaises(E.OfficeHourOverlap):                 # shares the second slot -> nothing is added
            advisor_service.create_office_hours(self.advisor.user, start + timedelta(minutes=30), start + timedelta(hours=1, minutes=30))
        self.assertEqual(OfficeHourSlot.objects.filter(advisor=self.advisor).count(), 3)   # 1 from setUp + 2

    def test_misaligned_or_past_office_hours_rejected(self):
        start = next_aligned(days=2)
        with self.assertRaises(E.InvalidOfficeHour):
            advisor_service.create_office_hours(self.advisor.user, start + timedelta(minutes=10), start + timedelta(minutes=40))
        with self.assertRaises(E.InvalidOfficeHour):
            advisor_service.create_office_hours(self.advisor.user, next_aligned(days=-1), next_aligned(days=-1) + timedelta(minutes=30))

    def test_student_sees_only_own_advisors_free_slots_within_14_days(self):
        self.match()
        other_adv = AdvisorProfile.objects.create(user=mk_user("mehmet", "mehmet.demir@ankarabilim.edu.tr"))
        o = next_aligned(days=2)
        OfficeHourSlot.objects.create(advisor=other_adv, start=o, end=o + timedelta(minutes=30))
        far = next_aligned(days=20)
        far_slot = OfficeHourSlot.objects.create(advisor=self.advisor, start=far, end=far + timedelta(minutes=30))
        visible = list(svc.list_open_slots(self.student_user))
        self.assertEqual(visible, [self.slot])                      # not the other advisor's, not day 20
        self.assertNotIn(far_slot, visible)

    def test_booked_slot_disappears_and_cannot_be_deleted(self):
        self.match()
        svc.request_appointment(self.student_user, self.slot.id, "in_person")
        self.assertEqual(list(svc.list_open_slots(self.student_user)), [])
        with self.assertRaises(E.SlotHasAppointments):
            advisor_service.delete_office_hour(self.advisor.user, self.slot.id)

    def test_free_slot_can_be_deleted_only_by_its_owner(self):
        other = AdvisorProfile.objects.create(user=mk_user("mehmet", "mehmet.demir@ankarabilim.edu.tr"))
        with self.assertRaises(E.NotFound):
            advisor_service.delete_office_hour(other.user, self.slot.id)
        advisor_service.delete_office_hour(self.advisor.user, self.slot.id)
        self.assertFalse(OfficeHourSlot.objects.filter(pk=self.slot.pk).exists())
