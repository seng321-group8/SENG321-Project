from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from career_advising.models import Department, StudentProfile


class StudentProfileValidationTests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name="Computer Engineering")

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
