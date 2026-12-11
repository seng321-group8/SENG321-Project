"""API tests for GET /students/me/advisor (getMyAdvisor, #89).
They need the Django project (pytest-django / manage.py test) and run in CI."""
import unittest

try:
    from django.conf import settings
    if not settings.configured:
        raise ImportError
except ImportError:
    raise unittest.SkipTest("Django project not configured; run via pytest or `manage.py test`")

from datetime import datetime, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from career_advising import matching_service
from career_advising.accounts.authentication import token_secret
from career_advising.domain import tokens
from career_advising.models import (
    FINISHED,
    AdvisorProfile,
    Department,
    Interest,
    MatchingResult,
    MatchingRun,
    StudentProfile,
)

User = get_user_model()
URL = "/api/v1/students/me/advisor"


def make_user(email, role, full_name="Test User"):
    user = User(username=email, email=email, full_name=full_name, role=role, email_verified=True)
    user.set_password("correct-horse")
    user.save()
    return user


def client_for(user):
    client = APIClient()
    token = tokens.make_access_token(user.id, user.role, token_secret(), 3600)
    client.credentials(HTTP_AUTHORIZATION="Bearer " + token)
    return client


class MyAdvisorTests(TestCase):
    def setUp(self):
        self.cs = Department.objects.create(name="Computer Engineering")
        self.ee = Department.objects.create(name="Electrical Engineering")
        self.ai = Interest.objects.create(name="Artificial Intelligence")
        self.web = Interest.objects.create(name="Web Development")
        self.sec = Interest.objects.create(name="Cyber Security")

    def advisor(self, email="ayse.kaya@ankarabilim.edu.tr", department=None, interests=(), years=(1, 2, 3, 4)):
        user = make_user(email, "ADVISOR", "Ayse Kaya")
        profile = AdvisorProfile.objects.create(user=user, department=department or self.cs,
                                                served_years=list(years), bio="Career coaching.", offers_online=True)
        profile.interests.set(interests)
        return profile

    def student(self, number="230205030", year=2, department=None, interests=(), advisor=None):
        user = make_user(f"s{number}@ankarabilim.edu.tr", "STUDENT", f"Student {number}")
        profile = StudentProfile.objects.create(user=user, department=department or self.cs, year=year,
                                                gpa=Decimal("3.25"), advisor=advisor)
        profile.interests.set(interests)
        return profile

    def get(self, user=None):
        client = client_for(user) if user is not None else APIClient()
        return client.get(URL)

    def run_matching(self):
        run = matching_service.start_run("manual")
        matching_service.execute_run(run.id)
        return MatchingRun.objects.get(pk=run.id)

    def test_login_and_student_role_are_required(self):
        self.assertEqual(self.get().status_code, 401)
        for user in (self.advisor().user, make_user("admin@ankarabilim.edu.tr", "ADMIN")):
            res = self.get(user)
            self.assertEqual((res.status_code, res.json()["code"]), (403, "FORBIDDEN"), user.role)

    def test_waiting_student_gets_404_not_matched_yet(self):
        student = self.student()
        res = self.get(student.user)
        self.assertEqual((res.status_code, res.json()["code"]), (404, "NOT_MATCHED_YET"))
        self.assertIn("Sunday at 22:00", res.json()["message"])

    def test_student_without_a_profile_gets_404_not_matched_yet(self):
        user = make_user("s230205099@ankarabilim.edu.tr", "STUDENT")
        res = self.get(user)
        self.assertEqual((res.status_code, res.json()["code"]), (404, "NOT_MATCHED_YET"))

    def test_round_one_match_returns_advisor_and_reasons(self):
        advisor = self.advisor(interests=[self.ai, self.sec], years=[1, 2])
        student = self.student(year=2, interests=[self.ai])
        run = self.run_matching()
        res = self.get(student.user)
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(set(body), {"advisor", "assignedAt", "matchReasons"})
        shown = body["advisor"]
        self.assertEqual((shown["id"], shown["fullName"], shown["email"]),
                         (str(advisor.id), "Ayse Kaya", "ayse.kaya@ankarabilim.edu.tr"))
        self.assertEqual(shown["department"], {"id": str(self.cs.id), "name": "Computer Engineering"})
        self.assertEqual(sorted(i["name"] for i in shown["interests"]), ["Artificial Intelligence", "Cyber Security"])
        self.assertEqual((shown["servedYears"], shown["bio"], shown["offersOnline"]), ([1, 2], "Career coaching.", True))
        self.assertEqual((shown["quota"], shown["studentCount"], shown["googleCalendarConnected"]), (20, 1, False))
        reasons = body["matchReasons"]
        self.assertEqual((reasons["round"], reasons["score"]), (1, 4))          # 2 x 1 interest + department + year
        self.assertEqual(reasons["commonInterests"], [{"id": str(self.ai.id), "name": "Artificial Intelligence", "active": True}])
        self.assertEqual((reasons["sameDepartment"], reasons["servesStudentYear"]), (True, True))
        self.assertEqual(datetime.fromisoformat(body["assignedAt"]), run.finished_at)

    def test_round_two_when_the_advisor_does_not_serve_the_year(self):
        self.advisor(interests=[self.web], years=[4], department=self.ee)
        student = self.student(year=1, interests=[self.web])
        self.run_matching()
        reasons = self.get(student.user).json()["matchReasons"]
        self.assertEqual((reasons["round"], reasons["score"]), (2, 2))
        self.assertEqual((reasons["sameDepartment"], reasons["servesStudentYear"]), (False, False))
        self.assertEqual([i["name"] for i in reasons["commonInterests"]], ["Web Development"])

    def test_round_three_has_no_common_interest(self):
        self.advisor(interests=[self.sec], years=[1, 2, 3, 4])
        student = self.student(year=3, interests=[self.web])
        self.run_matching()
        reasons = self.get(student.user).json()["matchReasons"]
        self.assertEqual((reasons["round"], reasons["score"], reasons["commonInterests"]), (3, 2, []))
        self.assertEqual((reasons["sameDepartment"], reasons["servesStudentYear"]), (True, True))

    def test_each_student_sees_only_their_own_advisor(self):
        first = self.advisor(interests=[self.ai])
        second = self.advisor("can.yildiz@ankarabilim.edu.tr", interests=[self.web])
        a = self.student("230205030", interests=[self.ai])
        b = self.student("230205031", interests=[self.web])
        self.run_matching()
        self.assertEqual(self.get(a.user).json()["advisor"]["id"], str(first.id))
        self.assertEqual(self.get(b.user).json()["advisor"]["id"], str(second.id))

    def test_latest_result_for_the_current_advisor_is_used_after_a_rematch(self):
        old = self.advisor(interests=[self.ai])
        new = self.advisor("can.yildiz@ankarabilim.edu.tr", interests=[self.web, self.sec])
        student = self.student(interests=[self.web, self.sec], advisor=new)
        now = timezone.now()
        first = MatchingRun.objects.create(trigger="scheduled", status=FINISHED, started_at=now - timedelta(days=7),
                                           finished_at=now - timedelta(days=7))
        MatchingResult.objects.create(run=first, student=student, advisor=old, round=3, score=2)
        second = MatchingRun.objects.create(trigger="change_request", status=FINISHED, started_at=now - timedelta(hours=1),
                                            finished_at=now - timedelta(minutes=59))
        result = MatchingResult.objects.create(run=second, student=student, advisor=new, round=1, score=6,
                                               same_department=True, serves_student_year=True)
        result.shared_interests.set([self.web, self.sec])
        body = self.get(student.user).json()
        self.assertEqual(body["advisor"]["id"], str(new.id))
        self.assertEqual((body["matchReasons"]["round"], body["matchReasons"]["score"]), (1, 6))
        self.assertEqual(len(body["matchReasons"]["commonInterests"]), 2)
        self.assertEqual(datetime.fromisoformat(body["assignedAt"]), second.finished_at)

    def test_advisor_set_without_a_run_gets_reasons_from_current_profiles(self):
        advisor = self.advisor(interests=[self.ai], years=[2])
        student = self.student(year=2, interests=[self.ai], advisor=advisor)
        res = self.get(student.user)
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual((body["matchReasons"]["round"], body["matchReasons"]["score"]), (1, 4))
        self.assertEqual(datetime.fromisoformat(body["assignedAt"]), student.created_at)
