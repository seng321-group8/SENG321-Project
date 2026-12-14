"""Student and advisor profile validation boundaries (#92; T-SP-02 .. T-SP-06, FR-10, FR-11, D-25).

Model checks use `full_clean()`, so they run before the database is touched. The interest count rule
(1..5) is checked by the matching input validation that every profile goes through.
"""
import unittest
from decimal import Decimal

try:
    from django.conf import settings
    if not settings.configured:
        raise ImportError
except ImportError:
    raise unittest.SkipTest("Django project not configured; run via pytest or `manage.py test`")

from datetime import datetime, timezone

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from career_advising.domain import matching_batch as M
from career_advising.domain.errors import InvalidProfile
from career_advising.models import AdvisorProfile, Department, StudentProfile

T0 = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)


class StudentProfileFieldBoundaries(SimpleTestCase):
    """GPA 0.00..4.00 and year 1..4 (boundary table in docs/test-scenario-matrix.md)."""

    def setUp(self):
        self.dept = Department(name="Software Engineering")

    def profile(self, gpa=Decimal("3.00"), year=2):
        return StudentProfile(department=self.dept, year=year, gpa=gpa)

    def errors_for(self, profile):
        try:
            profile.clean_fields(exclude=["user", "department"])
        except ValidationError as exc:
            return exc.message_dict
        return {}

    def test_gpa_boundaries_are_accepted(self):                       # T-SP-02
        for gpa in (Decimal("0.00"), Decimal("4.00")):
            with self.subTest(gpa=gpa):
                self.assertNotIn("gpa", self.errors_for(self.profile(gpa=gpa)))

    def test_gpa_outside_the_range_is_rejected(self):                 # T-SP-03
        for gpa in (Decimal("-0.01"), Decimal("4.01")):
            with self.subTest(gpa=gpa):
                self.assertIn("gpa", self.errors_for(self.profile(gpa=gpa)))

    def test_gpa_with_more_than_two_decimals_is_rejected(self):
        self.assertIn("gpa", self.errors_for(self.profile(gpa=Decimal("3.555"))))

    def test_year_boundaries(self):                                    # T-SP-04
        for year in (1, 4):
            with self.subTest(year=year):
                self.assertNotIn("year", self.errors_for(self.profile(year=year)))
        for year in (0, 5):
            with self.subTest(year=year):
                self.assertIn("year", self.errors_for(self.profile(year=year)))


class AdvisorProfileFieldBoundaries(SimpleTestCase):
    def test_quota_must_be_at_least_one(self):
        advisor = AdvisorProfile(department=Department(name="Software Engineering"), quota=0)
        with self.assertRaises(ValidationError) as ctx:
            advisor.clean_fields(exclude=["user", "department"])
        self.assertIn("quota", ctx.exception.message_dict)
        AdvisorProfile(quota=1).clean_fields(exclude=["user", "department"])  # 1 is the lowest valid quota


class InterestCountBoundaries(unittest.TestCase):
    """D-25: a profile has between 1 and 5 interests."""

    def student(self, n_interests, year=3):
        return M.StudentInput(id="s", year=year, department_id=1, interests=frozenset(range(n_interests)),
                              registered_at=T0)

    def test_one_and_five_interests_are_accepted(self):               # T-SP-05
        for n in (1, 5):
            with self.subTest(interests=n):
                self.assertIsNone(M.validate_student(self.student(n)))

    def test_zero_and_six_interests_are_rejected(self):               # T-SP-06
        for n in (0, 6):
            with self.subTest(interests=n):
                with self.assertRaises(InvalidProfile) as ctx:
                    M.validate_student(self.student(n))
                self.assertEqual(ctx.exception.status_code, 400)

    def test_administrator_limit_is_respected(self):                   # FR-10: the limit can be changed
        M.validate_student(self.student(3), max_interests=3)
        with self.assertRaises(InvalidProfile):
            M.validate_student(self.student(4), max_interests=3)

    def test_year_outside_1_to_4_is_rejected_by_matching_input(self):
        for year in (0, 5):
            with self.subTest(year=year):
                with self.assertRaises(InvalidProfile):
                    M.validate_student(self.student(2, year=year))
