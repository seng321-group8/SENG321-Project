"""API tests for the advisor endpoints (#128): profile, office hours, my students, free slots."""
from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase

from career_advising.models import AdvisorProfile, Appointment, Department, Interest, OfficeHour, StudentProfile

User = get_user_model()
BASE = "/api/v1/advisors/"


def make_user(email, role, name=""):
    return User.objects.create_user(username=email, email=email, password="secret123", role=role,
                                    email_verified=True, full_name=name)


class AdvisorApiBase(APITestCase):
    def setUp(self):
        self.department = Department.objects.create(name="Computer Engineering")
        self.interests = [Interest.objects.create(name=f"Interest {i}") for i in range(7)]
        self.retired = Interest.objects.create(name="Retired", active=False)
        self.advisor_user = make_user("ada.lovelace@ankarabilim.edu.tr", "ADVISOR", "Ada Lovelace")
        self.other_user = make_user("alan.turing@ankarabilim.edu.tr", "ADVISOR", "Alan Turing")
        self.advisor = AdvisorProfile.objects.create(user=self.advisor_user, department=self.department)
        self.other = AdvisorProfile.objects.create(user=self.other_user, department=self.department)
        self.student_user = make_user("s230205030@ankarabilim.edu.tr", "STUDENT", "Student One")
        self.student = StudentProfile.objects.create(user=self.student_user, department=self.department, year=2,
                                                     gpa="3.20", advisor=self.advisor)
        self.stranger_user = make_user("s230205031@ankarabilim.edu.tr", "STUDENT")
        self.stranger = StudentProfile.objects.create(user=self.stranger_user, department=self.department, year=2,
                                                      gpa="2.10", advisor=self.other)
        self.admin = make_user("admin@ankarabilim.edu.tr", "ADMIN")


class ProfileTests(AdvisorApiBase):
    def payload(self, **extra):
        body = {"interestIds": [str(self.interests[0].id), str(self.interests[1].id)], "servedYears": [3, 1, 2],
                "bio": "Career coach", "offersOnline": True}
        body.update(extra)
        return body

    def test_requires_login_and_advisor_role(self):
        self.assertEqual(self.client.get(BASE + "me/profile").status_code, 401)
        for user in (self.student_user, self.admin):
            self.client.force_authenticate(user)
            response = self.client.get(BASE + "me/profile")
            self.assertEqual(response.status_code, 403)
            self.assertEqual(response.data["code"], "FORBIDDEN")

    def test_get_and_save_profile(self):
        self.client.force_authenticate(self.advisor_user)
        before = self.client.get(BASE + "me/profile")
        self.assertEqual(before.status_code, 200)
        self.assertEqual(before.data["quota"], 20)
        saved = self.client.put(BASE + "me/profile", self.payload(), format="json")
        self.assertEqual(saved.status_code, 200, saved.data)
        self.assertEqual(saved.data["servedYears"], [1, 2, 3])
        self.assertEqual(saved.data["bio"], "Career coach")
        self.assertTrue(saved.data["offersOnline"])
        self.assertEqual({i["name"] for i in saved.data["interests"]}, {"Interest 0", "Interest 1"})
        self.assertEqual(saved.data["quota"], 20)            # quota is administrator-only

    def test_profile_change_does_not_touch_students(self):
        self.client.force_authenticate(self.advisor_user)
        self.client.put(BASE + "me/profile", self.payload(servedYears=[4]), format="json")
        self.student.refresh_from_db()
        self.assertEqual(self.student.advisor_id, self.advisor.id)

    def test_validation_errors(self):
        self.client.force_authenticate(self.advisor_user)
        too_many = [str(i.id) for i in self.interests[:6]]
        bad_bodies = [
            self.payload(interestIds=[]),
            self.payload(interestIds=too_many),
            self.payload(interestIds=[str(self.retired.id)]),
            self.payload(interestIds=[str(self.interests[0].id)] * 2),
            self.payload(servedYears=[]),
            self.payload(servedYears=[0]),
            self.payload(servedYears=[5]),
            self.payload(bio="x" * 1001),
        ]
        for body in bad_bodies:
            response = self.client.put(BASE + "me/profile", body, format="json")
            self.assertEqual(response.status_code, 400, body)
            self.assertEqual(response.data["code"], "VALIDATION_ERROR")

    def test_retired_interest_may_stay(self):
        self.advisor.interests.add(self.retired)
        self.client.force_authenticate(self.advisor_user)
        body = self.payload(interestIds=[str(self.retired.id), str(self.interests[0].id)])
        self.assertEqual(self.client.put(BASE + "me/profile", body, format="json").status_code, 200)


class MyStudentsTests(AdvisorApiBase):
    def test_lists_only_own_students_with_gpa(self):
        self.client.force_authenticate(self.advisor_user)
        response = self.client.get(BASE + "me/students")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([s["studentNo"] for s in response.data], ["230205030"])
        self.assertEqual(response.data[0]["gpa"], 3.2)
        self.assertEqual(response.data[0]["matchStatus"], "matched")

    def test_student_cannot_list(self):
        self.client.force_authenticate(self.student_user)
        self.assertEqual(self.client.get(BASE + "me/students").status_code, 403)


class OfficeHourTests(AdvisorApiBase):
    def create(self, day=2, start="14:00", end="16:00", **extra):
        return self.client.post(BASE + "me/office-hours",
                                {"dayOfWeek": day, "startTime": start, "endTime": end, **extra}, format="json")

    def test_create_list_and_delete(self):
        self.client.force_authenticate(self.advisor_user)
        created = self.create(location="Block B, Room 214")
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data["startTime"], "14:00")
        self.assertEqual(created.data["advisorId"], str(self.advisor.id))
        listed = self.client.get(BASE + "me/office-hours")
        self.assertEqual([i["id"] for i in listed.data], [created.data["id"]])
        self.assertEqual(self.client.delete(BASE + "me/office-hours/" + created.data["id"]).status_code, 204)
        self.assertEqual(OfficeHour.objects.count(), 0)

    def test_invalid_ranges(self):
        self.client.force_authenticate(self.advisor_user)
        for body in [(2, "16:00", "14:00"), (2, "14:00", "14:45"), (9, "14:00", "15:00"), (2, "2pm", "3pm")]:
            response = self.create(*body)
            self.assertEqual(response.status_code, 400, body)
            self.assertEqual(response.data["code"], "VALIDATION_ERROR")

    def test_overlap_is_409_but_touching_is_fine(self):
        self.client.force_authenticate(self.advisor_user)
        self.assertEqual(self.create().status_code, 201)
        clash = self.create(start="15:00", end="17:00")
        self.assertEqual(clash.status_code, 409)
        self.assertEqual(clash.data["code"], "OFFICE_HOUR_OVERLAP")
        self.assertEqual(self.create(start="16:00", end="17:00").status_code, 201)
        self.assertEqual(self.create(day=3).status_code, 201)

    def test_other_advisors_hours_are_invisible(self):
        hour = OfficeHour.objects.create(advisor=self.other, day_of_week=1, start_time="09:00", end_time="10:00")
        self.client.force_authenticate(self.advisor_user)
        self.assertEqual(self.client.get(BASE + "me/office-hours").data, [])
        self.assertEqual(self.client.delete(BASE + f"me/office-hours/{hour.id}").status_code, 404)
        self.assertEqual(self.client.delete(BASE + "me/office-hours/not-a-uuid").status_code, 404)

    def test_delete_blocked_by_future_active_appointment(self):
        hour = OfficeHour.objects.create(advisor=self.advisor, day_of_week=1, start_time="09:00", end_time="10:00")
        start = timezone.now() + timedelta(days=2)
        Appointment.objects.create(student=self.student, advisor=self.advisor, office_hour=hour, start_at=start,
                                   end_at=start + timedelta(minutes=30), meeting_type="in_person")
        self.client.force_authenticate(self.advisor_user)
        response = self.client.delete(BASE + f"me/office-hours/{hour.id}")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["code"], "OFFICE_HOUR_HAS_ACTIVE_APPOINTMENTS")
        self.assertTrue(OfficeHour.objects.filter(id=hour.id).exists())

    def test_student_cannot_manage_office_hours(self):
        self.client.force_authenticate(self.student_user)
        self.assertEqual(self.create().status_code, 403)


class AvailableSlotsTests(AdvisorApiBase):
    def setUp(self):
        super().setUp()
        tomorrow = timezone.localtime(timezone.now() + timedelta(days=1))
        self.day = tomorrow.isoweekday()
        self.hour = OfficeHour.objects.create(advisor=self.advisor, day_of_week=self.day, start_time="10:00",
                                              end_time="11:00", location="B-214")
        self.url = BASE + f"{self.advisor.id}/available-slots"

    def test_student_sees_own_advisors_free_slots(self):
        self.client.force_authenticate(self.student_user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertGreaterEqual(len(response.data), 2)
        first = response.data[0]
        self.assertEqual(first["officeHourId"], str(self.hour.id))
        self.assertEqual(first["location"], "B-214")
        starts = [s["startAt"] for s in response.data]
        self.assertEqual(starts, sorted(starts))

    def test_booked_slot_disappears(self):
        self.client.force_authenticate(self.student_user)
        before = self.client.get(self.url).data
        taken = datetime.fromisoformat(before[0]["startAt"])
        Appointment.objects.create(student=self.stranger, advisor=self.advisor, office_hour=self.hour, start_at=taken,
                                   end_at=taken + timedelta(minutes=30), meeting_type="online")
        after = self.client.get(self.url).data
        self.assertEqual(len(after), len(before) - 1)
        self.assertNotIn(before[0]["startAt"], [s["startAt"] for s in after])

    def test_other_advisors_slots_are_forbidden(self):
        self.client.force_authenticate(self.stranger_user)         # belongs to the other advisor
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["code"], "FORBIDDEN")

    def test_requires_login_and_valid_query(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.client.force_authenticate(self.student_user)
        self.assertEqual(self.client.get(self.url, {"from": "nonsense"}).status_code, 400)
        self.assertEqual(self.client.get(BASE + "not-a-uuid/available-slots").status_code, 404)

    def test_waiting_student_and_admin_are_forbidden(self):
        waiting = make_user("s230205032@ankarabilim.edu.tr", "STUDENT")
        StudentProfile.objects.create(user=waiting, department=self.department, year=1, gpa="3.00")
        for user in (waiting, self.admin):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_advisor_can_view_own_slots(self):
        self.client.force_authenticate(self.advisor_user)
        self.assertEqual(self.client.get(self.url).status_code, 200)
