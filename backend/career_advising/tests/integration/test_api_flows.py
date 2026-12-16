"""API integration tests (#172): complete flows through the HTTP API, the database and the e-mail backend.

TransactionTestCase commits every request like the running system, so on_commit work (e-mails, the matching
run) really happens and parallel requests use separate database connections. In CI the tests run against
PostgreSQL (.github/workflows/integration.yml); the parallel booking test needs PostgreSQL and is skipped on SQLite.
"""
import re
import threading
from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.db import connection, connections
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from career_advising.models import AdvisorProfile, Appointment, Department, Interest, StudentProfile

API = "/api/v1"
PASSWORD = "DemoPass123"
ADMIN = "admin.demo@ankarabilim.edu.tr"
STUDENT = "s230000001@ankarabilim.edu.tr"


@override_settings(
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
    MATCHING_RUN_ASYNC=False,
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
class ApiFlowTestCase(TransactionTestCase):
    """Every test starts from the demo data of seed_demo."""

    def setUp(self):
        call_command("seed_demo", stdout=StringIO())
        mail.outbox = []

    def client_for(self, email):
        client = APIClient()
        response = client.post(f"{API}/auth/login", {"email": email, "password": PASSWORD}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['token']}")
        return client

    def run_matching(self):
        response = self.client_for(ADMIN).post(f"{API}/admin/matching-runs", format="json")
        self.assertEqual(response.status_code, 202, response.content)

    def advisor_of(self, email):
        return StudentProfile.objects.get(user__email=email).advisor

    def first_slot(self, client, advisor, index=0):
        response = client.get(f"{API}/advisors/{advisor.pk}/available-slots")
        self.assertEqual(response.status_code, 200, response.content)
        slots = response.json()
        self.assertGreater(len(slots), index)
        return slots[index]

    def book(self, client, slot):
        return client.post(
            f"{API}/appointments",
            {"officeHourId": slot["officeHourId"], "startAt": slot["startAt"], "meetingType": "in_person"},
            format="json",
        )

    def add_student(self, number, advisor):
        email = f"s{number}@ankarabilim.edu.tr"
        user = get_user_model().objects.create_user(
            username=email, email=email, password=PASSWORD, role="STUDENT", email_verified=True, full_name=f"Student {number}"
        )
        profile = StudentProfile.objects.create(user=user, department=advisor.department, year=3, gpa="3.00", advisor=advisor)
        profile.interests.set(advisor.interests.all()[:1])
        return email


class RegistrationFlowTests(ApiFlowTestCase):
    def test_register_verify_and_log_in(self):
        client = APIClient()
        email = "s230000099@ankarabilim.edu.tr"
        response = client.post(f"{API}/auth/register", {"email": email, "password": PASSWORD, "fullName": "New Student"}, format="json")
        self.assertEqual(response.status_code, 201, response.content)

        response = client.post(f"{API}/auth/login", {"email": email, "password": PASSWORD}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "EMAIL_NOT_VERIFIED")

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [email])
        token = re.search(r"token=([\w\-.]+)", mail.outbox[0].body).group(1)
        self.assertEqual(client.post(f"{API}/auth/verify-email", {"token": token}, format="json").status_code, 200)
        self.assertEqual(client.post(f"{API}/auth/verify-email", {"token": token}, format="json").status_code, 409)

        student = self.client_for(email)
        self.assertEqual(student.get(f"{API}/students/me/advisor").status_code, 404)

    def test_roles_are_enforced(self):
        self.assertEqual(APIClient().get(f"{API}/admin/advisors").status_code, 401)
        self.assertEqual(self.client_for(STUDENT).get(f"{API}/admin/advisors").status_code, 403)
        self.assertEqual(self.client_for(ADMIN).get(f"{API}/admin/advisors").status_code, 200)


class MatchingFlowTests(ApiFlowTestCase):
    def test_profile_matching_and_my_advisor(self):
        email = "s230000099@ankarabilim.edu.tr"
        user = get_user_model().objects.create_user(
            username=email, email=email, password=PASSWORD, role="STUDENT", email_verified=True, full_name="New Student"
        )
        student = self.client_for(email)
        department = Department.objects.get(name="Software Engineering")
        interests = [str(i.pk) for i in Interest.objects.filter(name__in=["Machine Learning", "Web Development"])]
        response = student.put(
            f"{API}/students/me/profile",
            {"year": 3, "departmentId": str(department.pk), "gpa": "3.20", "interestIds": interests},
            format="json",
        )
        self.assertIn(response.status_code, (200, 201), response.content)
        self.assertEqual(student.get(f"{API}/students/me/advisor").status_code, 404)

        self.run_matching()
        runs = self.client_for(ADMIN).get(f"{API}/admin/matching-runs?limit=1").json()
        self.assertEqual(runs[0]["status"], "COMPLETED")
        self.assertEqual(self.client_for(ADMIN).get(f"{API}/admin/students/waiting").json(), [])

        response = student.get(f"{API}/students/me/advisor")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.json()["matchReasons"])

        advisor = StudentProfile.objects.get(user=user).advisor
        advisor_client = self.client_for(advisor.user.email)
        listed = [item["fullName"] for item in advisor_client.get(f"{API}/advisors/me/students").json()]
        self.assertIn("New Student", listed)


class AppointmentFlowTests(ApiFlowTestCase):
    def setUp(self):
        super().setUp()
        self.run_matching()
        self.advisor = self.advisor_of(STUDENT)
        self.student = self.client_for(STUDENT)
        self.advisor_client = self.client_for(self.advisor.user.email)
        mail.outbox = []

    def test_request_confirm_calendar_and_cancel(self):
        slot = self.first_slot(self.student, self.advisor)
        response = self.book(self.student, slot)
        self.assertEqual(response.status_code, 201, response.content)
        appointment = response.json()
        self.assertEqual(appointment["status"], "REQUESTED")
        self.assertEqual([m.to for m in mail.outbox], [[self.advisor.user.email]])

        response = self.advisor_client.post(f"{API}/appointments/{appointment['id']}/confirm", {}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["status"], "CONFIRMED")
        self.assertEqual(len(mail.outbox), 3)  # request + confirmation to both

        response = self.student.get(f"{API}/appointments/{appointment['id']}/calendar.ics")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"BEGIN:VCALENDAR", response.content)

        self.assertNotIn(slot["startAt"], [s["startAt"] for s in self.student.get(f"{API}/advisors/{self.advisor.pk}/available-slots").json()])

        response = self.student.post(f"{API}/appointments/{appointment['id']}/cancel", {"reason": ""}, format="json")
        self.assertEqual(response.status_code, 400)
        response = self.student.post(f"{API}/appointments/{appointment['id']}/cancel", {"reason": "I have an exam."}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["status"], "CANCELLED")
        self.assertIn(slot["startAt"], [s["startAt"] for s in self.student.get(f"{API}/advisors/{self.advisor.pk}/available-slots").json()])
        self.assertGreaterEqual(len(mail.outbox), 4)

    def test_one_active_appointment_and_reject_with_reason(self):
        response = self.book(self.student, self.first_slot(self.student, self.advisor, 0))
        self.assertEqual(response.status_code, 201)
        second = self.book(self.student, self.first_slot(self.student, self.advisor, 0))
        self.assertEqual(second.status_code, 409)

        appointment_id = response.json()["id"]
        response = self.advisor_client.post(f"{API}/appointments/{appointment_id}/reject", {"reason": ""}, format="json")
        self.assertEqual(response.status_code, 400)
        response = self.advisor_client.post(f"{API}/appointments/{appointment_id}/reject", {"reason": "Away that day."}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["status"], "REJECTED")
        self.assertEqual(self.book(self.student, self.first_slot(self.student, self.advisor, 0)).status_code, 201)

    def test_cancellation_locked_within_30_minutes(self):
        start = timezone.now() + timedelta(minutes=20)
        student = StudentProfile.objects.get(user__email=STUDENT)
        item = Appointment.objects.create(
            student=student, advisor=self.advisor, office_hour=self.advisor.office_hours.first(), start_at=start,
            end_at=start + timedelta(minutes=30), meeting_type="in_person", status="CONFIRMED",
        )
        response = self.student.post(f"{API}/appointments/{item.pk}/cancel", {"reason": "Too late now."}, format="json")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["code"], "CANCELLATION_WINDOW_CLOSED")

    def test_parallel_requests_for_the_same_slot(self):
        if connection.vendor != "postgresql":
            self.skipTest("needs PostgreSQL: SQLite does not allow parallel writers")
        clients = [self.client_for(self.add_student(n, self.advisor)) for n in ("230000097", "230000098")]
        slot = self.first_slot(clients[0], self.advisor)
        results = []

        def request(client):
            try:
                results.append(self.book(client, slot))
            finally:
                connections.close_all()

        threads = [threading.Thread(target=request, args=(client,)) for client in clients]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sorted(r.status_code for r in results), [201, 409])
        self.assertEqual([r.json()["code"] for r in results if r.status_code == 409], ["SLOT_ALREADY_BOOKED"])
        self.assertEqual(Appointment.objects.filter(start_at=slot["startAt"], advisor=self.advisor).count(), 1)


class AdvisorChangeFlowTests(ApiFlowTestCase):
    def test_approved_change_cancels_future_appointments(self):
        self.run_matching()
        old_advisor = self.advisor_of(STUDENT)
        student = self.client_for(STUDENT)
        booked = self.book(student, self.first_slot(student, old_advisor))
        self.assertEqual(booked.status_code, 201)

        response = student.post(
            f"{API}/advisor-change-requests",
            {"reason": "field_mismatch", "explanation": "My interests moved to a different field this term."},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(student.post(
            f"{API}/advisor-change-requests",
            {"reason": "other", "explanation": "A second request while the first one is pending."},
            format="json",
        ).status_code, 409)

        response = self.client_for(ADMIN).post(
            f"{API}/admin/advisor-change-requests/{response.json()['id']}/decision", {"decision": "APPROVED"}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.content)
        new_advisor = self.advisor_of(STUDENT)
        self.assertNotEqual(new_advisor.pk, old_advisor.pk)
        self.assertEqual(Appointment.objects.get(pk=booked.json()["id"]).status, "CANCELLED")
        self.assertTrue(AdvisorProfile.objects.filter(pk=new_advisor.pk).exists())
