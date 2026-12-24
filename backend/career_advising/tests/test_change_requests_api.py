"""API and transaction tests for advisor change requests (#91)."""

from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from career_advising.models import (
    APPROVED,
    FINISHED,
    PENDING,
    REJECTED,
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
LIST = "/api/v1/advisor-change-requests"
DECISION = "/api/v1/admin/advisor-change-requests/{}/decision"


def user(email, role):
    return User.objects.create_user(
        username=email, email=email, password="test-password",
        full_name=email.split("@")[0], role=role, email_verified=True)


class ChangeRequestApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = user("admin@ankarabilim.edu.tr", "ADMIN")
        self.student_user = user("s230205030@ankarabilim.edu.tr", "STUDENT")
        self.other_user = user("s230205031@ankarabilim.edu.tr", "STUDENT")
        self.old_user = user("old@ankarabilim.edu.tr", "ADVISOR")
        self.new_user = user("new@ankarabilim.edu.tr", "ADVISOR")
        self.department = Department.objects.create(name="Computer Engineering")
        self.interest = Interest.objects.create(name="AI")
        self.old = AdvisorProfile.objects.create(
            user=self.old_user, department=self.department, served_years=[2], quota=20)
        self.new = AdvisorProfile.objects.create(
            user=self.new_user, department=self.department, served_years=[2], quota=20)
        self.old.interests.add(self.interest)
        self.new.interests.add(self.interest)
        self.student = StudentProfile.objects.create(
            user=self.student_user, department=self.department, year=2,
            gpa=Decimal("3.25"), advisor=self.old)
        self.student.interests.add(self.interest)
        self.other = StudentProfile.objects.create(
            user=self.other_user, department=self.department, year=2,
            gpa=Decimal("2.50"), advisor=self.old)
        self.other.interests.add(self.interest)

    def as_user(self, acting_user):
        self.client.force_authenticate(user=acting_user)

    def create(self, explanation="My advisor's schedule conflicts with my classes."):
        self.as_user(self.student_user)
        return self.client.post(
            LIST, {"reason": "time_conflict", "explanation": explanation}, format="json")

    def decide(self, change, decision, note=None):
        self.as_user(self.admin)
        body = {"decision": decision}
        if note is not None:
            body["decisionNote"] = note
        return self.client.post(DECISION.format(change.id), body, format="json")

    def request_row(self):
        return AdvisorChangeRequest.objects.get(student=self.student)

    def test_roles_and_private_request_list(self):
        self.assertEqual(self.client.get(LIST).status_code, 401)
        self.as_user(self.old_user)
        self.assertEqual(self.client.get(LIST).status_code, 403)
        self.assertEqual(self.client.post(LIST, {}, format="json").status_code, 403)
        self.assertEqual(self.client.post(DECISION.format(self.old.id), {}, format="json").status_code, 403)
        self.as_user(self.admin)
        self.assertEqual(self.client.post(LIST, {}, format="json").status_code, 403)

        created = self.create()
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["status"], PENDING)
        self.assertEqual(created.json()["studentName"], self.student_user.get_full_name())
        self.assertEqual(created.json()["currentAdvisorId"], str(self.old.id))
        self.assertIsNone(created.json()["outcome"])
        self.as_user(self.other_user)
        self.assertEqual(self.client.get(LIST).json(), [])
        self.as_user(self.student_user)
        self.assertEqual(self.client.get(LIST).json()[0]["studentName"], self.student_user.get_full_name())
        self.as_user(self.admin)
        self.assertEqual(self.client.get(LIST).json()[0]["studentName"], self.student_user.get_full_name())
        self.assertEqual(self.client.get(LIST + "?status=APPROVED").json(), [])
        self.assertEqual(self.client.get(LIST + "?status=INVALID").status_code, 400)

    def test_input_validation_and_one_pending_request(self):
        self.as_user(self.student_user)
        for body in (
            {"reason": "unknown", "explanation": "Long enough explanation for this test."},
            {"reason": "time_conflict", "explanation": "too short"},
            {"reason": "time_conflict", "explanation": "x" * 1001},
        ):
            response = self.client.post(LIST, body, format="json")
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json()["code"], "VALIDATION_ERROR")
        self.assertEqual(self.create().status_code, 201)
        duplicate = self.create()
        self.assertEqual((duplicate.status_code, duplicate.json()["code"]),
                         (409, "PENDING_REQUEST_EXISTS"))
        self.assertEqual(AdvisorChangeRequest.objects.count(), 1)

    def test_student_without_advisor_cannot_create_request(self):
        self.student.advisor = None
        self.student.save(update_fields=["advisor"])
        response = self.create()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "VALIDATION_ERROR")

    def test_rejection_requires_note_and_never_changes_assignment(self):
        self.create()
        change = self.request_row()
        self.assertEqual(self.decide(change, REJECTED).status_code, 400)
        self.assertEqual(self.decide(change, REJECTED, "four").status_code, 400)
        response = self.decide(change, REJECTED, "Insufficient justification")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["decisionNote"], "Insufficient justification")
        self.assertEqual(response.json()["status"], REJECTED)
        self.student.refresh_from_db()
        self.assertEqual(self.student.advisor_id, self.old.id)
        self.assertEqual(MatchingRun.objects.count(), 0)
        again = self.decide(change, APPROVED)
        self.assertEqual((again.status_code, again.json()["code"]),
                         (409, "REQUEST_ALREADY_DECIDED"))

    def test_approval_reassigns_and_cancels_only_future_active_old_appointments(self):
        self.create()
        change = self.request_row()
        office_hour = OfficeHour.objects.create(
            advisor=self.old, day_of_week=1, start_time="10:00", end_time="11:00")
        start = timezone.now() + timedelta(days=2)
        future = Appointment.objects.create(
            student=self.student, advisor=self.old, office_hour=office_hour,
            start_at=start, end_at=start + timedelta(minutes=30),
            meeting_type="in_person", status="CONFIRMED")
        past_start = timezone.now() - timedelta(days=2)
        past = Appointment.objects.create(
            student=self.student, advisor=self.old, office_hour=office_hour,
            start_at=past_start, end_at=past_start + timedelta(minutes=30),
            meeting_type="in_person", status="COMPLETED")
        with self.captureOnCommitCallbacks(execute=True):
            response = self.decide(change, APPROVED)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["outcome"], "reassigned")
        self.assertEqual(response.json()["newAdvisorId"], str(self.new.id))
        self.student.refresh_from_db()
        future.refresh_from_db()
        past.refresh_from_db()
        self.assertEqual(self.student.advisor_id, self.new.id)
        self.assertEqual(future.status, "CANCELLED")
        self.assertIsNotNone(future.cancelled_at)
        self.assertEqual(past.status, "COMPLETED")
        run = MatchingRun.objects.get(change_request=change)
        self.assertEqual((run.trigger, run.status, run.processed_count, run.assigned_count),
                         ("change_request", FINISHED, 1, 1))
        self.assertEqual(MatchingResult.objects.get(run=run).advisor_id, self.new.id)
        self.assertEqual([message.to for message in mail.outbox],
                         [[self.student_user.email], [self.old_user.email]])
        self.assertTrue(all("METHOD:CANCEL" in message.attachments[0][1]
                            for message in mail.outbox[:2]))
        self.assertTrue(all("Advisor change approved." in message.body
                            for message in mail.outbox[:2]))

    def test_approval_without_alternative_keeps_advisor_and_appointments(self):
        self.new.delete()
        self.create()
        change = self.request_row()
        office_hour = OfficeHour.objects.create(
            advisor=self.old, day_of_week=1, start_time="10:00", end_time="11:00")
        start = timezone.now() + timedelta(days=2)
        future = Appointment.objects.create(
            student=self.student, advisor=self.old, office_hour=office_hour,
            start_at=start, end_at=start + timedelta(minutes=30),
            meeting_type="in_person", status="REQUESTED")
        with self.captureOnCommitCallbacks(execute=True):
            response = self.decide(change, APPROVED)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["outcome"], "kept_current_advisor")
        self.assertIsNone(response.json()["newAdvisorId"])
        self.student.refresh_from_db()
        future.refresh_from_db()
        self.assertEqual(self.student.advisor_id, self.old.id)
        self.assertEqual(future.status, "REQUESTED")
        self.assertEqual(MatchingResult.objects.get(run__change_request=change).advisor_id, None)
        self.assertEqual([message.to for message in mail.outbox], [[self.student_user.email]])

    def test_a_running_match_blocks_decision_without_partial_changes(self):
        self.create()
        change = self.request_row()
        MatchingRun.objects.create(trigger="manual", status="RUNNING")
        response = self.decide(change, APPROVED)
        self.assertEqual(response.status_code, 409)
        change.refresh_from_db()
        self.assertEqual(change.status, PENDING)
        self.assertEqual(MatchingRun.objects.count(), 1)

    def test_bad_or_repeated_decision_returns_404_or_409(self):
        self.as_user(self.admin)
        self.assertEqual(self.client.post(DECISION.format("not-a-uuid"),
                                          {"decision": APPROVED}, format="json").status_code, 404)
        self.create()
        change = self.request_row()
        self.assertEqual(self.decide(change, APPROVED).status_code, 200)
        second = self.decide(change, APPROVED)
        self.assertEqual((second.status_code, second.json()["code"]),
                         (409, "REQUEST_ALREADY_DECIDED"))
