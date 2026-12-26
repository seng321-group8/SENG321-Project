"""CV use cases (#168): upload or replace, download, delete, advisor download (US-23, US-24).
The file lives in MEDIA_ROOT (the CV volume of docker-compose.yml), named after the student id; the original
file name is kept only for display."""
from django.db import transaction
from django.http import FileResponse
from django.utils import timezone

from ..admin_api.services import as_uuid
from ..domain import cv_rules
from ..domain.errors import Forbidden, NotFound, ValidationFailed
from ..models import AdvisorProfile, StudentProfile


def _iso(value):
    return timezone.localtime(value).isoformat()


def cv_info(profile):
    return {"fileName": profile.cv_file_name, "sizeBytes": profile.cv_size_bytes,
            "uploadedAt": _iso(profile.cv_uploaded_at)}


def _own_profile(user, lock=False):
    query = StudentProfile.objects.select_for_update() if lock else StudentProfile.objects
    profile = query.filter(user=user).first()
    if profile is None:
        raise Forbidden("Save your student profile first.")
    return profile


def _remove_file(profile):
    if profile.cv_file:
        profile.cv_file.delete(save=False)


@transaction.atomic
def upload_cv(user, uploaded):
    """Save or replace the CV. A rejected file never touches the stored one."""
    if uploaded is None:
        raise ValidationFailed(details=[{"field": "file", "message": "Choose a PDF file to upload."}])
    head = uploaded.read(len(cv_rules.PDF_SIGNATURE))
    uploaded.seek(0)
    cv_rules.validate_cv(head, uploaded.size)
    profile = _own_profile(user, lock=True)
    _remove_file(profile)                                   # same name, so the old file must go first
    profile.cv_file.save(f"{profile.id}.pdf", uploaded, save=False)
    profile.cv_file_name = cv_rules.display_name(uploaded.name)
    profile.cv_size_bytes = uploaded.size
    profile.cv_uploaded_at = timezone.now()
    profile.save(update_fields=["cv_file", "cv_file_name", "cv_size_bytes", "cv_uploaded_at"])
    return cv_info(profile)


def _file_response(profile):
    if not profile.cv_file:
        raise NotFound("No CV has been uploaded.")
    try:
        handle = profile.cv_file.open("rb")
    except FileNotFoundError:
        raise NotFound("No CV has been uploaded.") from None
    return FileResponse(handle, content_type="application/pdf", as_attachment=True,
                        filename=profile.cv_file_name or cv_rules.DEFAULT_NAME)


def download_my_cv(user):
    return _file_response(_own_profile(user))


@transaction.atomic
def delete_my_cv(user):
    profile = _own_profile(user, lock=True)
    if not profile.cv_file:
        raise NotFound("No CV has been uploaded.")
    _remove_file(profile)
    profile.cv_file = None
    profile.cv_file_name, profile.cv_size_bytes, profile.cv_uploaded_at = "", None, None
    profile.save(update_fields=["cv_file", "cv_file_name", "cv_size_bytes", "cv_uploaded_at"])


def download_student_cv(user, student_id):
    """Only the student's current advisor (US-24); the old advisor loses access when the advisor changes."""
    profile = StudentProfile.objects.filter(id=as_uuid(student_id)).first()
    if profile is None:
        raise NotFound("Student not found.")
    advisor = AdvisorProfile.objects.filter(user=user).first()
    if advisor is None or profile.advisor_id != advisor.id:
        raise Forbidden()
    return _file_response(profile)
