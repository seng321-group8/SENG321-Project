"""API tests for the administrator endpoints and the matching run service (#129, #89).
They need the Django project (pytest-django / manage.py test) and run in CI."""
import io
import re
import unittest

try:
    from django.conf import settings
    if not settings.configured:
        raise ImportError
except ImportError:
    raise unittest.SkipTest("Django project not configured; run via pytest or `manage.py test`")

from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from career_advising.accounts.authentication import token_secret
from career_advising.domain import tokens
from career_advising.models import (
    FAILED,
    FINISHED,
    RUNNING,
    AdvisorProfile,
    Department,
    Interest,
    MatchingResult,
    MatchingRun,
    StudentProfile,
)

User = get_user_model()
BASE = "/api/v1/admin/"
PASSWORD = "correct-horse"


def make_user(email, role, full_name="Test User"):
    user = User(username=email, email=email, full_name=full_name, role=role, email_verified=True)
    user.set_password(PASSWORD)
    user.save()
    return user


def bearer(user):
    return "Bearer " + tokens.make_access_token(user.id, user.role, token_secret(), 3600)


class AdminApiCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = make_user("admin@ankarabilim.edu.tr", "ADMIN", "Admin User")
        self.client.credentials(HTTP_AUTHORIZATION=bearer(self.admin))
        self.cs = Department.objects.create(name="Computer Engineering")
        self.ee = Department.objects.create(name="Electrical Engineering")
        self.ai = Interest.objects.create(name="Artificial Intelligence")
        self.web = Interest.objects.create(name="Web Development")
        self.sec = Interest.objects.create(name="Cyber Security")

    def advisor(self, email="ayse.kaya@ankarabilim.edu.tr", department=None, interests=(), years=(1, 2, 3, 4), quota=20):
        user = make_user(email, "ADVISOR", email.split("@")[0].replace(".", " ").title())
        profile = AdvisorProfile.objects.create(user=user, department=department or self.cs, quota=quota,
                                                served_years=list(years))
        profile.interests.set(interests)
        return profile

    def student(self, number="230205030", year=2, department=None, interests=(), advisor=None):
        user = make_user(f"s{number}@ankarabilim.edu.tr", "STUDENT", f"Student {number}")
        profile = StudentProfile.objects.create(user=user, department=department or self.cs, year=year,
                                                gpa=Decimal("3.25"), advisor=advisor)
        profile.interests.set(interests)
        return profile

    def call(self, method, path, body=None, user="admin"):
        client = self.client
        if user is None:
            client = APIClient()
        elif user != "admin":
            client = APIClient()
            client.credentials(HTTP_AUTHORIZATION=bearer(user))
        return getattr(client, method)(BASE + path, body, format="json") if body is not None \
            else getattr(client, method)(BASE + path)


class RoleTests(AdminApiCase):
    def test_every_admin_endpoint_needs_login_and_the_admin_role(self):
        advisor = self.advisor()
        student = self.student()
        calls = [("get", "advisors", None), ("post", "advisors", {}),
                 ("patch", f"advisors/{advisor.id}/quota", {"quota": 5}),
                 ("post", "interests", {"name": "Robotics"}),
                 ("patch", f"interests/{self.ai.id}", {"active": False}),
                 ("get", "students/waiting", None), ("get", "matching-runs", None), ("post", "matching-runs", None)]
        for method, path, body in calls:
            self.assertEqual(self.call(method, path, body, user=None).status_code, 401, path)
            for other in (student.user, advisor.user):
                res = self.call(method, path, body, user=other)
                self.assertEqual((res.status_code, res.json()["code"]), (403, "FORBIDDEN"), (path, other.role))
        self.assertEqual(MatchingRun.objects.count(), 0)          # a forbidden "run now" starts nothing


class AdvisorTests(AdminApiCase):
    def test_list_shows_quota_and_current_student_count(self):
        advisor = self.advisor(interests=[self.ai], years=[3, 1])
        self.student("230205030", advisor=advisor)
        self.student("230205031")
        res = self.call("get", "advisors")
        self.assertEqual(res.status_code, 200)
        row = res.json()[0]
        self.assertEqual(row["id"], str(advisor.id))
        self.assertEqual(row["email"], "ayse.kaya@ankarabilim.edu.tr")
        self.assertEqual(row["status"], "ACTIVE")
        self.assertEqual((row["quota"], row["studentCount"]), (20, 1))
        self.assertEqual(row["servedYears"], [1, 3])
        self.assertEqual(row["department"], {"id": str(self.cs.id), "name": "Computer Engineering"})
        self.assertEqual(row["interests"], [{"id": str(self.ai.id), "name": "Artificial Intelligence", "active": True}])
        self.assertIsNone(row["bio"])
        self.assertFalse(row["offersOnline"])

    def test_create_advisor_gives_default_quota_and_sends_one_mail(self):
        with self.captureOnCommitCallbacks(execute=True):
            res = self.call("post", "advisors", {"email": " Mehmet.Demir@ANKARABILIM.edu.tr ",
                                                 "fullName": "Mehmet Demir", "departmentId": str(self.ee.id)})
        self.assertEqual(res.status_code, 201)
        body = res.json()
        self.assertEqual((body["email"], body["quota"], body["studentCount"]),
                         ("mehmet.demir@ankarabilim.edu.tr", 20, 0))
        self.assertEqual(body["status"], "PENDING_VERIFICATION")
        self.assertEqual(body["department"]["name"], "Electrical Engineering")
        user = User.objects.get(email="mehmet.demir@ankarabilim.edu.tr")
        self.assertEqual((user.role, user.email_verified), ("ADVISOR", False))
        self.assertTrue(AdvisorProfile.objects.filter(user=user, quota=20).exists())
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [user.email])

    def test_new_advisor_can_verify_and_log_in_with_the_mailed_password(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.call("post", "advisors", {"email": "mehmet.demir@ankarabilim.edu.tr", "fullName": "Mehmet Demir",
                                           "departmentId": str(self.cs.id), "quota": 7})
        body = mail.outbox[0].body
        token = re.search(r"token=([\w\-.]+)", body).group(1)
        password = re.search(r"temporary password: (\S+)", body).group(1)
        anon = APIClient()
        self.assertEqual(anon.post("/api/v1/auth/verify-email", {"token": token}, format="json").status_code, 200)
        res = anon.post("/api/v1/auth/login", {"email": "mehmet.demir@ankarabilim.edu.tr", "password": password},
                        format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["user"]["role"], "ADVISOR")
        advisor = AdvisorProfile.objects.get(user__email="mehmet.demir@ankarabilim.edu.tr")
        self.assertEqual(self.call("get", "advisors").json()[0]["status"], "ACTIVE")
        self.assertEqual(advisor.quota, 7)

    def test_create_advisor_rejects_bad_input_with_openapi_codes(self):
        ok = {"fullName": "Mehmet Demir", "departmentId": str(self.cs.id)}
        cases = [
            ({"email": "s230205030@ankarabilim.edu.tr", **ok}, 400, "ADVISOR_SELF_REGISTRATION_NOT_ALLOWED"),
            ({"email": "mehmet.demir@gmail.com", **ok}, 400, "EMAIL_DOMAIN_NOT_ALLOWED"),
            ({"email": "mehmet@ankarabilim.edu.tr", **ok}, 400, "VALIDATION_ERROR"),
            ({"email": "mehmet.demir@ankarabilim.edu.tr", "fullName": "Mehmet Demir",
              "departmentId": "11111111-1111-1111-1111-111111111111"}, 400, "VALIDATION_ERROR"),
            ({"email": "mehmet.demir@ankarabilim.edu.tr", **ok, "quota": 0}, 400, "VALIDATION_ERROR"),
        ]
        for body, status_code, code in cases:
            res = self.call("post", "advisors", body)
            self.assertEqual((res.status_code, res.json()["code"]), (status_code, code), body)
        self.assertEqual(AdvisorProfile.objects.count(), 0)

    def test_missing_fields_are_reported_per_field(self):
        res = self.call("post", "advisors", {"email": "mehmet.demir@ankarabilim.edu.tr"})
        self.assertEqual(res.status_code, 400)
        self.assertEqual({d["field"] for d in res.json()["details"]}, {"fullName", "departmentId"})

    def test_duplicate_advisor_email_is_409(self):
        self.advisor("mehmet.demir@ankarabilim.edu.tr")
        res = self.call("post", "advisors", {"email": "MEHMET.DEMIR@ankarabilim.edu.tr", "fullName": "Mehmet Demir",
                                             "departmentId": str(self.cs.id)})
        self.assertEqual((res.status_code, res.json()["code"]), (409, "EMAIL_ALREADY_REGISTERED"))

    def test_quota_can_be_raised_and_lowered_down_to_the_student_count(self):
        advisor = self.advisor()
        self.student("230205030", advisor=advisor)
        self.student("230205031", advisor=advisor)
        res = self.call("patch", f"advisors/{advisor.id}/quota", {"quota": 2})
        self.assertEqual((res.status_code, res.json()["quota"], res.json()["studentCount"]), (200, 2, 2))
        res = self.call("patch", f"advisors/{advisor.id}/quota", {"quota": 30})
        self.assertEqual((res.status_code, res.json()["quota"]), (200, 30))

    def test_quota_below_student_count_is_409_and_changes_nothing(self):
        advisor = self.advisor()
        self.student("230205030", advisor=advisor)
        self.student("230205031", advisor=advisor)
        res = self.call("patch", f"advisors/{advisor.id}/quota", {"quota": 1})
        self.assertEqual((res.status_code, res.json()["code"]), (409, "QUOTA_BELOW_STUDENT_COUNT"))
        advisor.refresh_from_db()
        self.assertEqual(advisor.quota, 20)

    def test_quota_input_and_id_errors(self):
        advisor = self.advisor()
        for bad in (0, -3, 501, "many", None):
            res = self.call("patch", f"advisors/{advisor.id}/quota", {"quota": bad})
            self.assertEqual((res.status_code, res.json()["code"]), (400, "VALIDATION_ERROR"), bad)
        for missing in ("11111111-1111-1111-1111-111111111111", "not-a-uuid"):
            res = self.call("patch", f"advisors/{missing}/quota", {"quota": 5})
            self.assertEqual((res.status_code, res.json()["code"]), (404, "NOT_FOUND"), missing)


class InterestTests(AdminApiCase):
    def test_create_trims_and_returns_the_interest(self):
        res = self.call("post", "interests", {"name": "  Mobile   Apps "})
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["name"], "Mobile Apps")
        self.assertTrue(res.json()["active"])
        self.assertTrue(Interest.objects.filter(name="Mobile Apps").exists())

    def test_duplicate_names_are_409_ignoring_case(self):
        for name in ("artificial intelligence", "ARTIFICIAL  INTELLIGENCE"):
            res = self.call("post", "interests", {"name": name})
            self.assertEqual((res.status_code, res.json()["code"]), (409, "INTEREST_ALREADY_EXISTS"), name)
        self.assertEqual(Interest.objects.filter(name__iexact="artificial intelligence").count(), 1)

    def test_name_length_is_validated(self):
        for name in ("A", " ", "x" * 51):
            res = self.call("post", "interests", {"name": name})
            self.assertEqual((res.status_code, res.json()["code"]), (400, "VALIDATION_ERROR"), name)

    def test_rename_and_case_change_of_the_same_interest(self):
        res = self.call("patch", f"interests/{self.web.id}", {"name": "Web Engineering"})
        self.assertEqual((res.status_code, res.json()["name"]), (200, "Web Engineering"))
        res = self.call("patch", f"interests/{self.web.id}", {"name": "WEB ENGINEERING"})
        self.assertEqual((res.status_code, res.json()["name"]), (200, "WEB ENGINEERING"))

    def test_rename_to_another_interests_name_is_409(self):
        res = self.call("patch", f"interests/{self.web.id}", {"name": "cyber security"})
        self.assertEqual((res.status_code, res.json()["code"]), (409, "INTEREST_ALREADY_EXISTS"))
        self.web.refresh_from_db()
        self.assertEqual(self.web.name, "Web Development")

    def test_deactivated_interest_stays_on_existing_profiles(self):
        student = self.student(interests=[self.ai])
        res = self.call("patch", f"interests/{self.ai.id}", {"active": False})
        self.assertEqual((res.status_code, res.json()["active"]), (200, False))
        self.assertEqual(list(student.interests.all()), [self.ai])
        res = self.call("patch", f"interests/{self.ai.id}", {"active": True})
        self.assertTrue(res.json()["active"])

    def test_patch_needs_a_field_and_a_known_id(self):
        res = self.call("patch", f"interests/{self.ai.id}", {})
        self.assertEqual((res.status_code, res.json()["code"]), (400, "VALIDATION_ERROR"))
        for missing in ("11111111-1111-1111-1111-111111111111", "nope"):
            res = self.call("patch", f"interests/{missing}", {"active": False})
            self.assertEqual((res.status_code, res.json()["code"]), (404, "NOT_FOUND"), missing)


class WaitingStudentsTests(AdminApiCase):
    def test_lists_only_unmatched_students_without_gpa(self):
        advisor = self.advisor()
        waiting = self.student("230205030", year=3, interests=[self.ai])
        self.student("230205031", advisor=advisor)
        res = self.call("get", "students/waiting")
        self.assertEqual(res.status_code, 200)
        rows = res.json()
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual((row["studentId"], row["studentNo"], row["year"]), (str(waiting.id), "230205030", 3))
        self.assertEqual((row["matchStatus"], row["advisorId"], row["hasCv"]), ("waiting", None, False))
        self.assertNotIn("gpa", row)
        self.assertEqual(row["interests"][0]["name"], "Artificial Intelligence")
        self.assertRegex(row["nextAssignmentAt"], r"T22:00:00\+03:00$")      # Sunday 22:00 Europe/Istanbul

    def test_empty_list_is_200(self):
        res = self.call("get", "students/waiting")
        self.assertEqual((res.status_code, res.json()), (200, []))


@override_settings(MATCHING_RUN_ASYNC=False)
class MatchingRunTests(AdminApiCase):
    def run_now(self):
        with self.captureOnCommitCallbacks(execute=True):
            return self.call("post", "matching-runs")

    def test_run_now_returns_202_then_assigns_waiting_students(self):
        advisor = self.advisor(interests=[self.ai], years=[2])
        other = self.advisor("can.yildiz@ankarabilim.edu.tr", interests=[self.web], years=[2])
        student = self.student(interests=[self.ai], year=2)
        res = self.run_now()
        self.assertEqual(res.status_code, 202)
        body = res.json()
        self.assertEqual((body["trigger"], body["status"], body["triggeredBy"]), ("manual", "RUNNING", str(self.admin.id)))
        student.refresh_from_db()
        self.assertEqual(student.advisor_id, advisor.id)                      # shared interest + year: round 1
        self.assertNotEqual(student.advisor_id, other.id)
        run = MatchingRun.objects.get(pk=body["id"])
        self.assertEqual((run.status, run.processed_count, run.assigned_count, run.waiting_count),
                         (FINISHED, 1, 1, 0))
        self.assertIsNotNone(run.finished_at)
        result = MatchingResult.objects.get(run=run, student=student)
        self.assertEqual((result.advisor_id, result.round, result.score), (advisor.id, 1, 4))
        self.assertEqual(list(result.shared_interests.all()), [self.ai])
        listed = self.call("get", "matching-runs").json()[0]
        self.assertEqual((listed["status"], listed["assignedCount"], listed["waitingCount"]), ("COMPLETED", 1, 0))
        self.assertIsNotNone(listed["finishedAt"])

    def test_quota_is_never_exceeded_and_the_rest_keep_waiting(self):
        advisor = self.advisor(interests=[self.ai], quota=1)
        self.student("230205030", interests=[self.ai])
        self.student("230205031", interests=[self.ai])
        self.run_now()
        self.assertEqual(StudentProfile.objects.filter(advisor=advisor).count(), 1)
        run = MatchingRun.objects.get()
        self.assertEqual((run.processed_count, run.assigned_count, run.waiting_count), (2, 1, 1))
        self.assertEqual(self.call("get", "students/waiting").json()[0]["matchStatus"], "waiting")

    def test_students_with_an_advisor_are_not_touched(self):
        first = self.advisor(interests=[self.ai])
        better = self.advisor("can.yildiz@ankarabilim.edu.tr", interests=[self.ai, self.web])
        matched = self.student("230205030", interests=[self.ai, self.web], advisor=first)
        self.run_now()
        matched.refresh_from_db()
        self.assertEqual(matched.advisor_id, first.id)
        self.assertEqual(MatchingRun.objects.get().processed_count, 0)
        self.assertEqual(better.students.count(), 0)

    def test_second_run_while_one_is_running_is_409(self):
        MatchingRun.objects.create(trigger="scheduled", status=RUNNING)
        res = self.run_now()
        self.assertEqual((res.status_code, res.json()["code"]), (409, "MATCHING_RUN_IN_PROGRESS"))
        self.assertEqual(MatchingRun.objects.count(), 1)

    def test_a_crashed_run_does_not_block_forever(self):
        old = MatchingRun.objects.create(trigger="scheduled", status=RUNNING,
                                         started_at=timezone.now() - timedelta(minutes=45))
        res = self.run_now()
        self.assertEqual(res.status_code, 202)
        old.refresh_from_db()
        self.assertEqual(old.status, FAILED)

    def test_history_is_newest_first_and_limited(self):
        now = timezone.now()
        for i in range(3):
            MatchingRun.objects.create(trigger="scheduled", status=FINISHED, started_at=now - timedelta(days=i))
        rows = self.call("get", "matching-runs").json()
        self.assertEqual(len(rows), 3)
        self.assertGreater(rows[0]["startedAt"], rows[2]["startedAt"])
        self.assertEqual(len(self.call("get", "matching-runs?limit=2").json()), 2)
        for bad in ("0", "101", "abc"):
            res = self.call("get", f"matching-runs?limit={bad}")
            self.assertEqual((res.status_code, res.json()["code"]), (400, "VALIDATION_ERROR"), bad)

    def test_weekly_command_creates_a_scheduled_run(self):
        advisor = self.advisor(interests=[self.sec])
        student = self.student(interests=[self.sec])
        call_command("run_weekly_matching", stdout=io.StringIO())
        run = MatchingRun.objects.get()
        self.assertEqual((run.trigger, run.status, run.triggered_by_id, run.assigned_count),
                         ("scheduled", FINISHED, None, 1))
        student.refresh_from_db()
        self.assertEqual(student.advisor_id, advisor.id)

