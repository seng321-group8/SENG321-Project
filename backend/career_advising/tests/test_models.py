"""Database constraints of the domain models (#86). They need the Django project (pytest-django) and run in CI."""
import unittest
from datetime import time, timedelta

try:
    from django.conf import settings
    if not settings.configured:
        raise ImportError
except ImportError:
    raise unittest.SkipTest("Django project not configured; run via pytest or `manage.py test`")

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from career_advising.models import (
    AdvisorChangeRequest,
    AdvisorProfile,
    Appointment,
    Department,
    Interest,
    MatchingResult,
    MatchingRun,
    OfficeHour,
    StudentProfile,
)

User = get_user_model()


def make_user(email, role="STUDENT"):
    return User.objects.create_user(username=email, email=email, password="x", role=role, email_verified=True,
                                    full_name=email.split("@")[0])


class ModelCase(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name="Software Engineering")
        self.advisor = AdvisorProfile.objects.create(user=make_user("ayse.yilmaz@ankarabilim.edu.tr", "ADVISOR"),
                                                     department=self.dept, served_years=[1, 2, 3, 4])
        self.s1 = self.student("s230205030")
        self.s2 = self.student("s230205031")
        self.hour = OfficeHour.objects.create(advisor=self.advisor, day_of_week=2, start_time=time(14), end_time=time(16))
        self.start = timezone.now() + timedelta(days=2)

    def student(self, number, year=3, gpa="3.10"):
        return StudentProfile.objects.create(user=make_user(f"{number}@ankarabilim.edu.tr"), department=self.dept,
                                             year=year, gpa=gpa)

    def appointment(self, student, start=None, status="REQUESTED"):
        start = start or self.start
        return Appointment.objects.create(student=student, advisor=self.advisor, office_hour=self.hour, start_at=start,
                                          end_at=start + timedelta(minutes=30), meeting_type="in_person", status=status)

    def assert_rejected(self, fn):
        with self.assertRaises(IntegrityError), transaction.atomic():
            fn()


class UserAndProfiles(ModelCase):
    def test_primary_keys_are_uuids_and_student_no_comes_from_the_email(self):
        self.assertEqual(len(str(self.s1.id)), 36)
        self.assertEqual(self.s1.user.student_no, "230205030")
        self.assertIsNone(self.advisor.user.student_no)

    def test_defaults(self):
        self.assertEqual(self.advisor.quota, 20)
        self.assertEqual(self.s1.match_status, "waiting")
        self.assertFalse(self.s1.has_cv)
        self.s1.advisor = self.advisor
        self.s1.save()
        self.assertEqual((self.s1.match_status, self.advisor.student_count), ("matched", 1))

    def test_year_gpa_and_quota_boundaries_are_enforced_by_the_database(self):
        for kwargs in ({"year": 0}, {"year": 5}, {"gpa": "-0.01"}, {"gpa": "4.01"}):
            self.assert_rejected(lambda kwargs=kwargs: StudentProfile.objects.filter(pk=self.s1.pk).update(**kwargs))
        for ok in ({"year": 1, "gpa": "0.00"}, {"year": 4, "gpa": "4.00"}):
            StudentProfile.objects.filter(pk=self.s1.pk).update(**ok)
        self.assert_rejected(lambda: AdvisorProfile.objects.filter(pk=self.advisor.pk).update(quota=0))

    def test_interest_names_are_unique_ignoring_case(self):
        Interest.objects.create(name="Siber Güvenlik")
        self.assert_rejected(lambda: Interest.objects.create(name="siber güvenlik"))
        self.assertTrue(Interest.objects.create(name="Ağ Güvenliği", active=False).id)


class OfficeHours(ModelCase):
    def test_day_and_time_range_checks(self):
        self.assert_rejected(lambda: OfficeHour.objects.create(advisor=self.advisor, day_of_week=8, start_time=time(9), end_time=time(10)))
        self.assert_rejected(lambda: OfficeHour.objects.create(advisor=self.advisor, day_of_week=0, start_time=time(9), end_time=time(10)))
        self.assert_rejected(lambda: OfficeHour.objects.create(advisor=self.advisor, day_of_week=1, start_time=time(10), end_time=time(10)))


class Appointments(ModelCase):
    def test_a_slot_holds_one_active_appointment(self):
        self.appointment(self.s1)
        self.assert_rejected(lambda: self.appointment(self.s2))

    def test_a_cancelled_or_rejected_slot_can_be_booked_again(self):
        first = self.appointment(self.s1)
        Appointment.objects.filter(pk=first.pk).update(status="CANCELLED")
        self.assertTrue(self.appointment(self.s2).id)

    def test_a_student_has_one_active_appointment(self):
        self.appointment(self.s1)
        self.assert_rejected(lambda: self.appointment(self.s1, start=self.start + timedelta(days=1)))

    def test_end_must_be_after_start(self):
        self.assert_rejected(lambda: Appointment.objects.create(
            student=self.s1, advisor=self.advisor, office_hour=self.hour, start_at=self.start, end_at=self.start,
            meeting_type="online"))


class ChangeRequestsAndMatching(ModelCase):
    def change_request(self, student, status="PENDING"):
        return AdvisorChangeRequest.objects.create(student=student, current_advisor=self.advisor, reason="other",
                                                   explanation="x" * 20, status=status)

    def test_one_pending_change_request_per_student(self):
        self.change_request(self.s1)
        self.assert_rejected(lambda: self.change_request(self.s1))
        self.assertTrue(self.change_request(self.s2).id)                      # another student is fine

    def test_a_decided_request_does_not_block_a_new_one(self):
        self.change_request(self.s1, status="REJECTED")
        self.assertTrue(self.change_request(self.s1).id)

    def test_only_one_matching_run_can_be_running(self):
        MatchingRun.objects.create(trigger="manual")
        self.assert_rejected(lambda: MatchingRun.objects.create(trigger="scheduled"))
        MatchingRun.objects.filter(status="RUNNING").update(status="COMPLETED")
        self.assertTrue(MatchingRun.objects.create(trigger="scheduled").id)

    def test_one_result_per_student_and_run(self):
        run = MatchingRun.objects.create(trigger="manual")
        MatchingResult.objects.create(run=run, student=self.s1, advisor=self.advisor, round=1, score=6)
        self.assert_rejected(lambda: MatchingResult.objects.create(run=run, student=self.s1))
        waiting = MatchingResult.objects.create(run=run, student=self.s2)      # waiting: no advisor, round or score
        self.assertEqual((waiting.advisor, waiting.round, waiting.score), (None, None, None))
