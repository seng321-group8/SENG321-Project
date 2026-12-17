"""API tests for the CV endpoints (#168): type, size, replace, delete and who may download."""
import shutil
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from career_advising.domain.cv_rules import MAX_BYTES
from career_advising.models import AdvisorProfile, Department, StudentProfile

User = get_user_model()
ME = "/api/v1/students/me/cv"
PDF = b"%PDF-1.7\n1 0 obj\n<< >>\nendobj\n%%EOF\n"


def make_user(email, role, name=""):
    return User.objects.create_user(username=email, email=email, password="secret123", role=role,
                                    email_verified=True, full_name=name)


def pdf(name="jane-doe-cv.pdf", content=PDF, content_type="application/pdf"):
    return SimpleUploadedFile(name, content, content_type=content_type)


def body(response):
    return b"".join(response.streaming_content)


class CvBase(APITestCase):
    def setUp(self):
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        self.addCleanup(override.disable)
        self.media = Path(media)
        self.department = Department.objects.create(name="Computer Engineering")
        self.advisor_user = make_user("ada.lovelace@ankarabilim.edu.tr", "ADVISOR", "Ada Lovelace")
        self.other_advisor_user = make_user("alan.turing@ankarabilim.edu.tr", "ADVISOR", "Alan Turing")
        self.advisor = AdvisorProfile.objects.create(user=self.advisor_user, department=self.department)
        self.other_advisor = AdvisorProfile.objects.create(user=self.other_advisor_user, department=self.department)
        self.student_user = make_user("s230205030@ankarabilim.edu.tr", "STUDENT", "Student One")
        self.student = StudentProfile.objects.create(user=self.student_user, department=self.department, year=2,
                                                     gpa="3.20", advisor=self.advisor)
        self.mate_user = make_user("s230205031@ankarabilim.edu.tr", "STUDENT", "Student Two")
        self.mate = StudentProfile.objects.create(user=self.mate_user, department=self.department, year=2,
                                                  gpa="2.10", advisor=self.other_advisor)
        self.admin = make_user("admin@ankarabilim.edu.tr", "ADMIN")

    def upload(self, user=None, **kwargs):
        self.client.force_authenticate(user or self.student_user)
        return self.client.put(ME, {"file": pdf(**kwargs)}, format="multipart")

    def stored_files(self):
        folder = self.media / "cv"
        return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


class UploadTests(CvBase):
    def test_upload_stores_the_pdf_and_returns_cv_info(self):
        response = self.upload()
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["fileName"], "jane-doe-cv.pdf")
        self.assertEqual(response.data["sizeBytes"], len(PDF))
        self.assertTrue(response.data["uploadedAt"])
        self.assertEqual(self.stored_files(), [f"{self.student.id}.pdf"])
        self.student.refresh_from_db()
        self.assertTrue(self.student.has_cv)

    def test_exactly_two_megabytes_is_accepted_and_one_byte_more_is_not(self):
        exact = PDF + b"0" * (MAX_BYTES - len(PDF))
        self.assertEqual(self.upload(content=exact).status_code, 200)
        big = PDF + b"0" * (MAX_BYTES - len(PDF) + 1)
        response = self.upload(content=big)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "CV_TOO_LARGE")

    def test_content_decides_the_type_not_the_name(self):
        for name, content, kind in (("cv.pdf", b"\x89PNG\r\n\x1a\n....", "application/pdf"),
                                    ("cv.pdf", b"PK\x03\x04zip", "application/pdf"),
                                    ("notes.txt", b"just text", "text/plain")):
            response = self.upload(name=name, content=content, content_type=kind)
            self.assertEqual(response.status_code, 400, name)
            self.assertEqual(response.data["code"], "CV_INVALID_TYPE")
        self.assertEqual(self.stored_files(), [])

    def test_a_pdf_with_a_wrong_name_or_type_is_still_accepted(self):
        self.assertEqual(self.upload(name="resume.bin", content_type="application/octet-stream").status_code, 200)
        self.assertEqual(StudentProfile.objects.get(pk=self.student.pk).cv_file_name, "resume.bin.pdf")

    def test_uploading_again_replaces_the_old_cv(self):
        self.upload()
        second = PDF + b"second version"
        response = self.upload(name="new.pdf", content=second)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["fileName"], "new.pdf")
        self.assertEqual(self.stored_files(), [f"{self.student.id}.pdf"])          # one file, no leftovers
        self.assertEqual(body(self.client.get(ME)), second)

    def test_a_rejected_upload_keeps_the_old_cv(self):
        self.upload()
        self.assertEqual(self.upload(content=b"not a pdf").status_code, 400)
        self.assertEqual(body(self.client.get(ME)), PDF)

    def test_missing_file_is_a_validation_error(self):
        self.client.force_authenticate(self.student_user)
        response = self.client.put(ME, {}, format="multipart")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "VALIDATION_ERROR")

    def test_login_and_student_role_are_required(self):
        self.assertEqual(self.client.put(ME, {"file": pdf()}, format="multipart").status_code, 401)
        for user in (self.advisor_user, self.admin):
            self.assertEqual(self.upload(user=user).status_code, 403)

    def test_student_without_a_saved_profile_is_forbidden(self):
        newcomer = make_user("s230205099@ankarabilim.edu.tr", "STUDENT")
        response = self.upload(user=newcomer)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.stored_files(), [])

    def test_students_cannot_overwrite_each_others_cv(self):
        self.upload()
        self.upload(user=self.mate_user, content=PDF + b"mate")
        self.assertEqual(len(self.stored_files()), 2)
        self.client.force_authenticate(self.student_user)
        self.assertEqual(body(self.client.get(ME)), PDF)


class DownloadAndDeleteTests(CvBase):
    def test_student_downloads_own_cv(self):
        self.upload()
        response = self.client.get(ME)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertIn("jane-doe-cv.pdf", response["Content-Disposition"])
        self.assertEqual(body(response), PDF)

    def test_download_and_delete_without_a_cv_are_404(self):
        self.client.force_authenticate(self.student_user)
        self.assertEqual(self.client.get(ME).status_code, 404)
        self.assertEqual(self.client.delete(ME).status_code, 404)

    def test_delete_removes_the_file_and_the_record(self):
        self.upload()
        self.assertEqual(self.client.delete(ME).status_code, 204)
        self.assertEqual(self.stored_files(), [])
        self.student.refresh_from_db()
        self.assertFalse(self.student.has_cv)
        self.assertEqual(self.student.cv_file_name, "")
        self.assertIsNone(self.student.cv_size_bytes)
        self.assertEqual(self.client.get(ME).status_code, 404)
        self.assertEqual(self.client.delete(ME).status_code, 404)

    def test_only_students_use_the_own_cv_endpoints(self):
        self.upload()
        for user in (self.advisor_user, self.admin):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(ME).status_code, 403)
            self.assertEqual(self.client.delete(ME).status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(ME).status_code, 401)
        self.assertEqual(self.client.delete(ME).status_code, 401)


class AdvisorDownloadTests(CvBase):
    def url(self, student=None):
        return f"/api/v1/students/{(student or self.student).id}/cv"

    def test_assigned_advisor_downloads(self):
        self.upload()
        self.client.force_authenticate(self.advisor_user)
        response = self.client.get(self.url())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertEqual(body(response), PDF)

    def test_everyone_else_gets_403(self):
        self.upload()
        for user in (self.other_advisor_user, self.mate_user, self.student_user, self.admin):
            self.client.force_authenticate(user)
            response = self.client.get(self.url())
            self.assertEqual(response.status_code, 403, user.email)
            self.assertEqual(response.data["code"], "FORBIDDEN")
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(self.url()).status_code, 401)

    def test_access_follows_the_current_advisor(self):
        self.upload()
        StudentProfile.objects.filter(pk=self.student.pk).update(advisor=self.other_advisor)
        self.client.force_authenticate(self.advisor_user)                 # the old advisor
        self.assertEqual(self.client.get(self.url()).status_code, 403)
        self.client.force_authenticate(self.other_advisor_user)           # the new advisor
        self.assertEqual(self.client.get(self.url()).status_code, 200)

    def test_unmatched_student_is_forbidden_for_every_advisor(self):
        self.upload()
        StudentProfile.objects.filter(pk=self.student.pk).update(advisor=None)
        for user in (self.advisor_user, self.other_advisor_user):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(self.url()).status_code, 403)

    def test_unknown_student_and_missing_cv_are_404(self):
        self.client.force_authenticate(self.advisor_user)
        self.assertEqual(self.client.get(self.url()).status_code, 404)            # assigned, but no CV yet
        self.assertEqual(self.client.get("/api/v1/students/3f2a8c3e-0000-4000-8000-000000000000/cv").status_code, 404)
        self.assertEqual(self.client.get("/api/v1/students/not-a-uuid/cv").status_code, 404)

    def test_deleted_cv_is_gone_for_the_advisor_too(self):
        self.upload()
        self.client.delete(ME)
        self.client.force_authenticate(self.advisor_user)
        self.assertEqual(self.client.get(self.url()).status_code, 404)

    def test_advisee_list_shows_has_cv(self):
        self.client.force_authenticate(self.advisor_user)
        self.assertFalse(self.client.get("/api/v1/advisors/me/students").data[0]["hasCv"])
        self.upload()
        self.client.force_authenticate(self.advisor_user)
        self.assertTrue(self.client.get("/api/v1/advisors/me/students").data[0]["hasCv"])
