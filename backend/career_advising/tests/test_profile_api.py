"""The public contract and ownership rules for issue #88."""

from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework.test import APITestCase

from career_advising.models import AdvisorProfile, Department, Interest, StudentProfile


class ProfileApiTests(APITestCase):
    def setUp(self):
        self.department = Department.objects.create(name="Computer Engineering")
        self.other_department = Department.objects.create(name="Software Engineering")
        self.interests = [Interest.objects.create(name=f"Interest {i}") for i in range(6)]
        self.inactive = Interest.objects.create(name="Retired", active=False)
        user_model = get_user_model()
        self.student = user_model.objects.create_user(
            username="s230205030@ankarabilim.edu.tr", email="s230205030@ankarabilim.edu.tr",
            password="secret123", role="STUDENT", email_verified=True, full_name="Student One",
        )
        self.other = user_model.objects.create_user(
            username="s230205031@ankarabilim.edu.tr", email="s230205031@ankarabilim.edu.tr",
            password="secret123", role="STUDENT", email_verified=True,
        )
        self.advisor = user_model.objects.create_user(
            username="ada.lovelace@ankarabilim.edu.tr", email="ada.lovelace@ankarabilim.edu.tr",
            password="secret123", role="ADVISOR", email_verified=True,
        )
        self.admin = user_model.objects.create_user(
            username="admin@ankarabilim.edu.tr", email="admin@ankarabilim.edu.tr",
            password="secret123", role="ADMIN", email_verified=True,
        )
        self.payload = {
            "year": 1, "departmentId": str(self.department.id), "gpa": 0,
            "interestIds": [str(self.interests[0].id)],
        }

    def test_authenticated_student_can_save_and_read_own_profile(self):
        self.client.force_authenticate(self.student)
        saved = self.client.put("/api/v1/students/me/profile", self.payload, format="json")
        self.assertEqual(saved.status_code, 200, saved.data)
        self.assertEqual(saved.data["studentNo"], "230205030")
        self.assertEqual(saved.data["matchStatus"], "waiting")
        self.assertIsNotNone(saved.data["nextAssignmentAt"])
        self.assertEqual(saved.data["gpa"], 0)
        self.assertEqual(self.client.get("/api/v1/students/me/profile").data["studentId"], saved.data["studentId"])

        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get("/api/v1/students/me/profile").status_code, 404)
        self.assertEqual(StudentProfile.objects.count(), 1)

    def test_rejects_invalid_values_and_preserves_existing_profile(self):
        self.client.force_authenticate(self.student)
        self.assertEqual(self.client.put("/api/v1/students/me/profile", self.payload, format="json").status_code, 200)
        invalid = [
            {"year": 0}, {"year": 5}, {"gpa": -0.01}, {"gpa": 4.01},
            {"departmentId": str(self.inactive.id)},
            {"interestIds": []},
            {"interestIds": [str(item.id) for item in self.interests]},
            {"interestIds": [str(self.inactive.id)]},
            {"interestIds": [str(self.interests[0].id)] * 2},
        ]
        for change in invalid:
            with self.subTest(change=change):
                response = self.client.put("/api/v1/students/me/profile", {**self.payload, **change}, format="json")
                self.assertEqual(response.status_code, 400, response.data)
                self.assertEqual(response.data["code"], "VALIDATION_ERROR")
        self.assertEqual(StudentProfile.objects.get(user=self.student).year, 1)

    def test_reference_lists_filter_inactive_and_limit_admin_query(self):
        self.client.force_authenticate(self.student)
        self.assertEqual(self.client.get("/api/v1/departments").status_code, 200)
        self.assertEqual(len(self.client.get("/api/v1/interests").data), 6)
        self.assertEqual(self.client.get("/api/v1/interests?includeInactive=true").status_code, 403)
        self.client.force_authenticate(self.admin)
        self.assertEqual(len(self.client.get("/api/v1/interests?includeInactive=true").data), 7)

    def test_profile_is_student_only_and_keeps_assignment(self):
        self.assertEqual(self.client.get("/api/v1/students/me/profile").status_code, 401)
        self.client.force_authenticate(self.advisor)
        self.assertEqual(self.client.put("/api/v1/students/me/profile", self.payload, format="json").status_code, 403)
        advisor_profile = AdvisorProfile.objects.create(user=self.advisor, department=self.department)
        profile = StudentProfile.objects.create(user=self.student, department=self.department, year=1, gpa="1.00",
                                                advisor=advisor_profile)
        profile.interests.set([self.interests[0]])
        self.client.force_authenticate(self.student)
        response = self.client.put("/api/v1/students/me/profile", {**self.payload, "year": 4, "gpa": 4}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["matchStatus"], "matched")
        self.assertIsNone(response.data["nextAssignmentAt"])
        profile.refresh_from_db()
        self.assertEqual(profile.advisor_id, advisor_profile.id)

    def test_existing_inactive_interest_can_be_kept_but_not_newly_selected(self):
        profile = StudentProfile.objects.create(user=self.student, department=self.department, year=2, gpa="2.00")
        profile.interests.set([self.inactive])
        self.client.force_authenticate(self.student)
        response = self.client.put("/api/v1/students/me/profile", {**self.payload,
                                   "interestIds": [str(self.inactive.id)]}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertFalse(response.data["interests"][0]["active"])
        self.client.force_authenticate(self.other)
        response = self.client.put("/api/v1/students/me/profile", {**self.payload,
                                   "interestIds": [str(self.inactive.id)]}, format="json")
        self.assertEqual(response.status_code, 400)

    @override_settings(MAX_PROFILE_INTERESTS=2)
    def test_configured_interest_limit_is_enforced(self):
        self.client.force_authenticate(self.student)
        ids = [str(item.id) for item in self.interests[:3]]
        response = self.client.put("/api/v1/students/me/profile", {**self.payload, "interestIds": ids}, format="json")
        self.assertEqual(response.status_code, 400)
