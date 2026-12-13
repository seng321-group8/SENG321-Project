"""API tests for the appointment endpoints (#90): request rules, decisions, cancellation lock, outcome, .ics."""
from datetime import datetime, timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from career_advising.models import AdvisorProfile, Appointment, Department, OfficeHour, StudentProfile

User = get_user_model()
URL = "/api/v1/appointments"


def make_user(email, role, name=""):
    return User.objects.create_user(username=email, email=email, password="secret123", role=role,
                                    email_verified=True, full_name=name)


class AppointmentBase(APITestCase):
    def setUp(self):
        self.department = Department.objects.create(name="Computer Engineering")
        self.advisor_user = make_user("ada.lovelace@ankarabilim.edu.tr", "ADVISOR", "Ada Lovelace")
        self.other_advisor_user = make_user("alan.turing@ankarabilim.edu.tr", "ADVISOR", "Alan Turing")
        self.advisor = AdvisorProfile.objects.create(user=self.advisor_user, department=self.department,
                                                     offers_online=True)
        self.other_advisor = AdvisorProfile.objects.create(user=self.other_advisor_user, department=self.department)
        self.student_user = make_user("s230205030@ankarabilim.edu.tr", "STUDENT", "Student One")
        self.student = StudentProfile.objects.create(user=self.student_user, department=self.department, year=2,
                                                     gpa="3.20", advisor=self.advisor)
        self.mate_user = make_user("s230205031@ankarabilim.edu.tr", "STUDENT", "Student Two")
        self.mate = StudentProfile.objects.create(user=self.mate_user, department=self.department, year=2,
                                                  gpa="2.10", advisor=self.advisor)
        self.stranger_user = make_user("s230205032@ankarabilim.edu.tr", "STUDENT")
        self.stranger = StudentProfile.objects.create(user=self.stranger_user, department=self.department, year=2,
                                                      gpa="2.50", advisor=self.other_advisor)
        # a weekly office hour that is on tomorrow's weekday, 10:00-12:00
        self.tomorrow = timezone.localtime(timezone.now() + timedelta(days=1)).replace(hour=10, minute=0, second=0,
                                                                                       microsecond=0)
        self.hour = OfficeHour.objects.create(advisor=self.advisor, day_of_week=self.tomorrow.isoweekday(),
                                              start_time="10:00", end_time="12:00", location="B-214")
        self.other_hour = OfficeHour.objects.create(advisor=self.other_advisor, day_of_week=self.tomorrow.isoweekday(),
                                                    start_time="10:00", end_time="12:00")

    def body(self, start=None, **extra):
        start = start or self.tomorrow
        data = {"officeHourId": str(self.hour.id), "startAt": start.isoformat(), "meetingType": "in_person"}
        data.update(extra)
        return data

    def book(self, user=None, **kwargs):
        self.client.force_authenticate(user or self.student_user)
        return self.client.post(URL, self.body(**kwargs), format="json")

    def make(self, student=None, status="REQUESTED", start=None, meeting_type="in_person"):
        start = start or self.tomorrow
        return Appointment.objects.create(
            student=student or self.student, advisor=self.advisor, office_hour=self.hour, start_at=start,
            end_at=start + timedelta(minutes=30), meeting_type=meeting_type, status=status, location="B-214")


class RequestTests(AppointmentBase):
    def test_student_requests_a_slot(self):
        response = self.book(note="CV review")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["status"], "REQUESTED")
        self.assertEqual(response.data["meetingType"], "in_person")
        self.assertEqual(response.data["location"], "B-214")
        self.assertEqual(response.data["advisorId"], str(self.advisor.id))
        self.assertEqual(response.data["studentId"], str(self.student.id))
        self.assertIsNone(response.data["calendarUrl"])
        self.assertEqual(response.data["note"], "CV review")
        end = datetime.fromisoformat(response.data["endAt"]) - datetime.fromisoformat(response.data["startAt"])
        self.assertEqual(end, timedelta(minutes=30))

    def test_requires_login_and_student_role(self):
        self.assertEqual(self.client.post(URL, self.body(), format="json").status_code, 401)
        for user in (self.advisor_user, self.advisor_user):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.post(URL, self.body(), format="json").status_code, 403)

    def test_other_advisors_office_hour_is_forbidden(self):
        response = self.book(officeHourId=str(self.other_hour.id))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["code"], "FORBIDDEN")

    def test_student_without_advisor_is_forbidden(self):
        self.student.advisor = None
        self.student.save()
        self.assertEqual(self.book().status_code, 403)

    def test_unknown_office_hour_is_404(self):
        self.assertEqual(self.book(officeHourId="3f2a8c3e-0000-4000-8000-000000000000").status_code, 404)

    def test_taken_slot_is_409(self):
        self.make(student=self.mate)
        response = self.book()
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["code"], "SLOT_ALREADY_BOOKED")

    def test_freed_slot_can_be_booked_again(self):
        self.make(student=self.mate, status="CANCELLED")
        self.assertEqual(self.book().status_code, 201)

    def test_only_one_active_appointment(self):
        self.assertEqual(self.book().status_code, 201)
        response = self.book(start=self.tomorrow + timedelta(minutes=30))
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["code"], "ACTIVE_APPOINTMENT_EXISTS")

    def test_finished_appointment_does_not_block(self):
        self.make(status="COMPLETED", start=self.tomorrow - timedelta(days=7))
        self.assertEqual(self.book().status_code, 201)

    def test_invalid_start_times(self):
        for start in (self.tomorrow + timedelta(minutes=10), self.tomorrow - timedelta(days=7),
                      self.tomorrow + timedelta(days=28), self.tomorrow + timedelta(hours=3)):
            response = self.book(start=start)
            self.assertEqual(response.status_code, 400, start)
            self.assertEqual(response.data["code"], "INVALID_START_TIME")

    def test_online_needs_an_advisor_who_offers_it(self):
        self.assertEqual(self.book(meetingType="online").status_code, 201)
        self.advisor.offers_online = False
        self.advisor.save()
        self.client.force_authenticate(self.mate_user)
        response = self.client.post(URL, self.body(start=self.tomorrow + timedelta(minutes=30), meetingType="online"),
                                    format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "ONLINE_NOT_OFFERED")

    def test_validation_errors(self):
        self.client.force_authenticate(self.student_user)
        for body in ({}, self.body(meetingType="ONLINE"), self.body(meetingType="phone"),
                     self.body(note="x" * 501), self.body(startAt="soon"), self.body(officeHourId="nope")):
            response = self.client.post(URL, body, format="json")
            self.assertEqual(response.status_code, 400, body)
            self.assertEqual(response.data["code"], "VALIDATION_ERROR")


class ReadTests(AppointmentBase):
    def test_lists_only_my_appointments(self):
        mine = self.make()
        self.make(student=self.mate, start=self.tomorrow + timedelta(minutes=30))
        self.client.force_authenticate(self.student_user)
        self.assertEqual([a["id"] for a in self.client.get(URL).data], [str(mine.id)])
        self.client.force_authenticate(self.advisor_user)
        self.assertEqual(len(self.client.get(URL).data), 2)
        self.client.force_authenticate(self.other_advisor_user)
        self.assertEqual(self.client.get(URL).data, [])

    def test_status_filter_and_unknown_status(self):
        self.make(status="CONFIRMED")
        self.client.force_authenticate(self.student_user)
        self.assertEqual(len(self.client.get(URL, {"status": "CONFIRMED"}).data), 1)
        self.assertEqual(self.client.get(URL, {"status": "REQUESTED"}).data, [])
        self.assertEqual(self.client.get(URL, {"status": "WHATEVER"}).status_code, 400)

    def test_requires_login(self):
        self.assertEqual(self.client.get(URL).status_code, 401)

    def test_details_only_for_the_two_parties(self):
        item = self.make()
        self.client.force_authenticate(self.student_user)
        self.assertEqual(self.client.get(f"{URL}/{item.id}").status_code, 200)
        self.client.force_authenticate(self.advisor_user)
        self.assertEqual(self.client.get(f"{URL}/{item.id}").status_code, 200)
        for user in (self.mate_user, self.other_advisor_user):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(f"{URL}/{item.id}").status_code, 403)
        self.assertEqual(self.client.get(f"{URL}/not-a-uuid").status_code, 404)


class DecisionTests(AppointmentBase):
    def test_advisor_confirms_in_person(self):
        item = self.make()
        self.client.force_authenticate(self.advisor_user)
        response = self.client.post(f"{URL}/{item.id}/confirm", {}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "CONFIRMED")
        self.assertEqual(response.data["calendarUrl"], f"/appointments/{item.id}/calendar.ics")
        self.assertIsNone(response.data["meetingLink"])

    def test_online_needs_a_manual_link_without_google(self):
        item = self.make(meeting_type="online")
        self.client.force_authenticate(self.advisor_user)
        missing = self.client.post(f"{URL}/{item.id}/confirm", {}, format="json")
        self.assertEqual(missing.status_code, 400)
        self.assertEqual(missing.data["code"], "MEETING_LINK_REQUIRED")
        self.assertEqual(self.client.post(f"{URL}/{item.id}/confirm", {"meetingLink": "not a url"},
                                          format="json").status_code, 400)
        done = self.client.post(f"{URL}/{item.id}/confirm", {"meetingLink": "https://meet.example.com/abc"},
                                format="json")
        self.assertEqual(done.status_code, 200, done.data)
        self.assertEqual(done.data["meetingLink"], "https://meet.example.com/abc")
        self.assertEqual(done.data["meetingLinkSource"], "manual")

    def test_google_connected_creates_the_link(self):
        self.advisor.google_calendar_connected = True
        self.advisor.save()
        item = self.make(meeting_type="online")
        self.client.force_authenticate(self.advisor_user)
        with mock.patch("career_advising.appointment_api.services.try_create_meet_link",
                        return_value="https://meet.google.com/abc-defg-hij"):
            response = self.client.post(f"{URL}/{item.id}/confirm", {}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["meetingLinkSource"], "google_meet")

    def test_reject_frees_the_slot_and_the_student(self):
        item = self.make()
        self.client.force_authenticate(self.advisor_user)
        response = self.client.post(f"{URL}/{item.id}/reject", {"reason": "I am away that day"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "REJECTED")
        self.assertEqual(response.data["rejectionReason"], "I am away that day")
        self.assertEqual(self.book().status_code, 201)

    def test_reject_needs_a_reason(self):
        item = self.make()
        self.client.force_authenticate(self.advisor_user)
        self.assertEqual(self.client.post(f"{URL}/{item.id}/reject", {"reason": "no"}, format="json").status_code, 400)
        self.assertEqual(self.client.post(f"{URL}/{item.id}/reject", {}, format="json").status_code, 400)

    def test_only_the_appointments_advisor_decides(self):
        item = self.make()
        for user in (self.student_user, self.other_advisor_user):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.post(f"{URL}/{item.id}/confirm", {}, format="json").status_code, 403)
            self.assertEqual(self.client.post(f"{URL}/{item.id}/reject", {"reason": "not mine"},
                                              format="json").status_code, 403)

    def test_no_longer_pending_is_409(self):
        item = self.make(status="CANCELLED")
        self.client.force_authenticate(self.advisor_user)
        for path, body in (("confirm", {}), ("reject", {"reason": "too late"})):
            response = self.client.post(f"{URL}/{item.id}/{path}", body, format="json")
            self.assertEqual(response.status_code, 409)
            self.assertEqual(response.data["code"], "APPOINTMENT_STATE_CONFLICT")


class CancelTests(AppointmentBase):
    def cancel(self, item, user, reason="Exam moved to this time"):
        self.client.force_authenticate(user)
        return self.client.post(f"{URL}/{item.id}/cancel", {"reason": reason}, format="json")

    def test_student_and_advisor_can_cancel(self):
        for user, who in ((self.student_user, "student"), (self.advisor_user, "advisor")):
            item = self.make(status="CONFIRMED")
            response = self.cancel(item, user)
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(response.data["status"], "CANCELLED")
            self.assertEqual(response.data["cancelledBy"], who)
            self.assertEqual(response.data["cancellationReason"], "Exam moved to this time")
            item.delete()

    def test_reason_is_required(self):
        item = self.make()
        self.assertEqual(self.cancel(item, self.student_user, reason="no").status_code, 400)

    def test_outsiders_cannot_cancel(self):
        item = self.make()
        self.assertEqual(self.cancel(item, self.mate_user).status_code, 403)
        self.assertEqual(self.cancel(item, self.other_advisor_user).status_code, 403)

    def test_thirty_minute_lock(self):
        now = timezone.now()
        locked = self.make(status="CONFIRMED", start=now + timedelta(minutes=25))
        for user in (self.student_user, self.advisor_user):
            response = self.cancel(locked, user)
            self.assertEqual(response.status_code, 409)
            self.assertEqual(response.data["code"], "CANCELLATION_WINDOW_CLOSED")
        locked.delete()
        open_item = self.make(status="CONFIRMED", start=now + timedelta(minutes=40))
        self.assertEqual(self.cancel(open_item, self.student_user).status_code, 200)

    def test_final_states_are_409(self):
        for status in ("CANCELLED", "REJECTED", "COMPLETED", "NO_SHOW"):
            item = self.make(status=status)
            response = self.cancel(item, self.student_user)
            self.assertEqual(response.status_code, 409, status)
            self.assertEqual(response.data["code"], "APPOINTMENT_STATE_CONFLICT")
            item.delete()

    def test_cancelled_slot_is_free_again(self):
        item = self.make()
        self.assertEqual(self.cancel(item, self.student_user).status_code, 200)
        self.assertEqual(self.book(user=self.mate_user).status_code, 201)


class OutcomeTests(AppointmentBase):
    def patch(self, item, status="COMPLETED", user=None):
        self.client.force_authenticate(user or self.advisor_user)
        return self.client.patch(f"{URL}/{item.id}", {"status": status}, format="json")

    def past(self, status="CONFIRMED"):
        return self.make(status=status, start=timezone.now() - timedelta(hours=1))

    def test_advisor_marks_completed_or_no_show(self):
        self.assertEqual(self.patch(self.past()).data["status"], "COMPLETED")
        Appointment.objects.all().delete()
        self.assertEqual(self.patch(self.past(), "NO_SHOW").data["status"], "NO_SHOW")

    def test_not_started_or_not_confirmed_is_409(self):
        future = self.make(status="CONFIRMED")
        self.assertEqual(self.patch(future).status_code, 409)
        requested = self.make(student=self.mate, status="REQUESTED", start=timezone.now() - timedelta(hours=1))
        response = self.patch(requested)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["code"], "APPOINTMENT_STATE_CONFLICT")

    def test_only_the_advisor_and_valid_values(self):
        item = self.past()
        self.assertEqual(self.patch(item, user=self.student_user).status_code, 403)
        self.assertEqual(self.patch(item, user=self.other_advisor_user).status_code, 403)
        self.assertEqual(self.patch(item, status="CANCELLED").status_code, 400)


class CalendarTests(AppointmentBase):
    def test_ics_only_for_confirmed(self):
        item = self.make()
        self.client.force_authenticate(self.student_user)
        response = self.client.get(f"{URL}/{item.id}/calendar.ics")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["code"], "APPOINTMENT_NOT_CONFIRMED")
        item.status = "CONFIRMED"
        item.save()
        response = self.client.get(f"{URL}/{item.id}/calendar.ics")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["Content-Type"].startswith("text/calendar"))
        text = response.content.decode()
        self.assertIn("BEGIN:VCALENDAR", text)
        self.assertIn(f"UID:appointment-{item.id}@ankarabilim.edu.tr", text)
        self.assertIn("LOCATION:B-214", text)

    def test_ics_only_for_the_parties(self):
        item = self.make(status="CONFIRMED")
        self.client.force_authenticate(self.mate_user)
        self.assertEqual(self.client.get(f"{URL}/{item.id}/calendar.ics").status_code, 403)
        self.client.force_authenticate(self.advisor_user)
        self.assertEqual(self.client.get(f"{URL}/{item.id}/calendar.ics").status_code, 200)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class AppointmentNotificationTests(AppointmentBase):
    def test_request_confirm_and_cancel_send_the_expected_mail(self):
        with self.captureOnCommitCallbacks(execute=True):
            booked = self.book()
        self.assertEqual(booked.status_code, 201, booked.data)
        appointment_id = booked.data["id"]
        self.assertEqual([message.to for message in mail.outbox], [[self.advisor_user.email]])
        self.assertFalse(mail.outbox[0].attachments)

        mail.outbox.clear()
        self.client.force_authenticate(self.advisor_user)
        with self.captureOnCommitCallbacks(execute=True):
            confirmed = self.client.post(f"{URL}/{appointment_id}/confirm", {}, format="json")
        self.assertEqual(confirmed.status_code, 200, confirmed.data)
        self.assertEqual({message.to[0] for message in mail.outbox},
                         {self.student_user.email, self.advisor_user.email})
        self.assertTrue(all("METHOD:REQUEST" in message.attachments[0][1]
                            for message in mail.outbox))

        mail.outbox.clear()
        self.client.force_authenticate(self.student_user)
        with self.captureOnCommitCallbacks(execute=True):
            cancelled = self.client.post(
                f"{URL}/{appointment_id}/cancel", {"reason": "Exam moved to this time"}, format="json")
        self.assertEqual(cancelled.status_code, 200, cancelled.data)
        self.assertEqual({message.to[0] for message in mail.outbox},
                         {self.student_user.email, self.advisor_user.email})
        self.assertTrue(all("Exam moved to this time" in message.body for message in mail.outbox))
        self.assertTrue(all("METHOD:CANCEL" in message.attachments[0][1]
                            for message in mail.outbox))

    def test_rejection_notifies_the_student_without_a_calendar_file(self):
        appointment = self.make()
        self.client.force_authenticate(self.advisor_user)
        with self.captureOnCommitCallbacks(execute=True):
            rejected = self.client.post(
                f"{URL}/{appointment.id}/reject", {"reason": "I am away that day"}, format="json")
        self.assertEqual(rejected.status_code, 200, rejected.data)
        self.assertEqual([message.to for message in mail.outbox], [[self.student_user.email]])
        self.assertFalse(mail.outbox[0].attachments)
