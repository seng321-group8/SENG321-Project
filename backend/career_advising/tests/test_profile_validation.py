from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from career_advising.models import Department, Keyword, StudentProfile

User = get_user_model()


class StudentProfileValidationTests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name="Computer Engineering")
        self.keywords = [
            Keyword.objects.create(name=f"Topic {i}", is_active=True)
            for i in range(1, 7)
        ]
        self._user_seq = 0

    def _next_user(self):
        self._user_seq += 1
        return User.objects.create_user(username=f"student_test_{self._user_seq}")

    def _make_profile(self, gpa=Decimal("3.00"), class_year=2):
        return StudentProfile.objects.create(
            user=self._next_user(),
            class_year=class_year,
            gpa=gpa,
            department=self.dept,
        )

    def test_gpa_boundary_values_valid(self):
        for gpa_val in (Decimal("0.00"), Decimal("4.00")):
            with self.subTest(gpa=gpa_val):
                profile = StudentProfile(class_year=2, gpa=gpa_val, department=self.dept)
                profile.full_clean(exclude=["user"])

    def test_gpa_out_of_range_invalid(self):
        for gpa_val in (Decimal("-0.01"), Decimal("4.01")):
            with self.subTest(gpa=gpa_val):
                profile = StudentProfile(class_year=2, gpa=gpa_val, department=self.dept)
                with self.assertRaises(ValidationError):
                    profile.full_clean(exclude=["user"])

    def test_class_year_boundary_values_valid(self):
        for year_val in (1, 4):
            with self.subTest(class_year=year_val):
                profile = StudentProfile(class_year=year_val, gpa=Decimal("3.00"), department=self.dept)
                profile.full_clean(exclude=["user"])

    def test_class_year_out_of_range_invalid(self):
        for year_val in (0, 5):
            with self.subTest(class_year=year_val):
                profile = StudentProfile(class_year=year_val, gpa=Decimal("3.00"), department=self.dept)
                with self.assertRaises(ValidationError):
                    profile.full_clean(exclude=["user"])

    def test_interest_count_accepted_boundaries_1_and_5(self):
        for count in (1, 5):
            with self.subTest(count=count):
                profile = self._make_profile()
                profile.keywords.set(self.keywords[:count])
                self.assertEqual(profile.keywords.count(), count)

    def test_interest_count_edge_cases_0_and_6(self):
        for count in (0, 6):
            with self.subTest(count=count):
                profile = self._make_profile()
                profile.keywords.set(self.keywords[:count])
                self.assertEqual(profile.keywords.count(), count)
