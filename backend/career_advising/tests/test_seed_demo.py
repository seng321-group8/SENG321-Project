"""Seed data loader (#97, D-28): 24 advisors, 44 interests, one administrator, demo students; safe to run twice."""
import json
import unittest
from datetime import timedelta
from io import StringIO
from pathlib import Path

try:
    from django.conf import settings
    if not settings.configured:
        raise ImportError
except ImportError:
    raise unittest.SkipTest("Django project not configured; run via pytest or `manage.py test`")

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.utils import timezone

from career_advising.management.commands.seed_demo import ADMIN_EMAIL, DEMO_STUDENTS, advisor_email
from career_advising.models import AdvisorProfile, Appointment, Department, Interest, OfficeHour, StudentProfile

SEED = json.loads((Path(settings.BASE_DIR).parent / "docs" / "data" / "advisor-seed.json").read_text(encoding="utf-8"))
User = get_user_model()


def seed(*args):
    out = StringIO()
    call_command("seed_demo", *args, stdout=out)
    return out.getvalue()


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])  # fast hashing in tests
class SeedDemoTests(TestCase):
    def test_loads_everything_from_the_file(self):
        output = seed()
        self.assertEqual(Department.objects.count(), len(SEED["departments"]))
        self.assertEqual(Interest.objects.count(), 44)
        self.assertEqual(AdvisorProfile.objects.count(), 24)
        self.assertEqual(StudentProfile.objects.count(), len(DEMO_STUDENTS))
        self.assertEqual(OfficeHour.objects.count(), sum(len(a["office_hours"]) for a in SEED["advisors"]))
        self.assertIn("Seed loaded", output)

    def test_advisor_fields_match_the_seed(self):
        seed()
        first = SEED["advisors"][0]
        profile = AdvisorProfile.objects.get(user__email=advisor_email(first["code"]))
        self.assertEqual(profile.user.full_name, f"Advisor {first['code']}")
        self.assertEqual(profile.user.role, "ADVISOR")
        self.assertEqual(profile.department.name, first["department"])
        self.assertEqual(sorted(profile.served_years), sorted(first["years_served"]))
        self.assertEqual(profile.quota, first["quota"])
        self.assertEqual(profile.offers_online, first["offers_online"])
        self.assertEqual({i.name for i in profile.interests.all()}, set(first["interests"]))
        self.assertEqual(profile.office_hours.count(), len(first["office_hours"]))

    def test_every_advisor_has_1_to_5_interests_and_at_least_one_office_hour(self):
        seed()
        for profile in AdvisorProfile.objects.all():
            with self.subTest(advisor=profile.user.email):
                self.assertTrue(1 <= profile.interests.count() <= 5)
                self.assertGreaterEqual(profile.office_hours.count(), 1)

    def test_demo_accounts_can_log_in(self):
        seed("--password", "Secret12345")
        admin = User.objects.get(email=ADMIN_EMAIL)
        self.assertEqual(admin.role, "ADMIN")
        for user in User.objects.all():
            with self.subTest(user=user.email):
                self.assertTrue(user.email_verified)
                self.assertTrue(user.check_password("Secret12345"))

    def test_demo_students_wait_for_the_first_matching_run(self):
        seed()
        for profile in StudentProfile.objects.all():
            with self.subTest(student=profile.user.email):
                self.assertIsNone(profile.advisor_id)
                self.assertTrue(1 <= profile.interests.count() <= 5)
                self.assertRegex(profile.user.email, r"^s[0-9]{9}@ankarabilim\.edu\.tr$")

    def test_running_twice_creates_no_duplicates(self):
        seed()
        seed()
        self.assertEqual(AdvisorProfile.objects.count(), 24)
        self.assertEqual(Interest.objects.count(), 44)
        self.assertEqual(User.objects.count(), 24 + 1 + len(DEMO_STUDENTS))
        self.assertEqual(OfficeHour.objects.count(), sum(len(a["office_hours"]) for a in SEED["advisors"]))

    def test_docker_startup_seeds_only_an_empty_database(self):
        self.assertIn("Seed loaded", seed("--if-empty"))
        admin = User.objects.get(email=ADMIN_EMAIL)
        admin.full_name = "Restored Administrator"
        admin.save(update_fields=["full_name"])
        self.assertIn("already present", seed("--if-empty"))
        admin.refresh_from_db()
        self.assertEqual(admin.full_name, "Restored Administrator")

    def test_running_again_keeps_office_hours_that_have_appointments(self):
        seed()
        student = StudentProfile.objects.first()
        advisor = AdvisorProfile.objects.get(user__email=advisor_email("ADV-01"))
        hour = advisor.office_hours.first()
        start = timezone.now() + timedelta(days=1)
        Appointment.objects.create(student=student, advisor=advisor, office_hour=hour, start_at=start,
                                   end_at=start + timedelta(minutes=30), meeting_type="in_person", status="REQUESTED")
        seed()  # used to fail with ProtectedError because all office hours were deleted and recreated
        self.assertTrue(OfficeHour.objects.filter(pk=hour.pk).exists())
        self.assertEqual(OfficeHour.objects.count(), sum(len(a["office_hours"]) for a in SEED["advisors"]))

    def test_no_students_option(self):
        seed("--no-students")
        self.assertEqual(StudentProfile.objects.count(), 0)

    def test_short_password_and_missing_file_are_rejected(self):
        with self.assertRaises(CommandError):
            seed("--password", "short")
        with self.assertRaises(CommandError):
            seed("--file", "/does/not/exist.json")

    def test_no_real_names_are_stored(self):
        seed()
        for profile in AdvisorProfile.objects.all():
            self.assertTrue(profile.user.full_name.startswith("Advisor ADV-"))
