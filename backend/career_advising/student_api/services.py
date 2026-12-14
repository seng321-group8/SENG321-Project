"""Student use cases on the assigned advisor (#89). Response names follow openapi.yaml (AdvisorAssignment)."""
from django.utils import timezone

from ..admin_api.services import advisor_dict, interest_dict
from ..domain import matching_batch
from ..domain.admin_errors import NotMatchedYet
from ..models import MatchingResult, StudentProfile


def _iso(value):
    return timezone.localtime(value).isoformat()


def _round_for(shared, serves_year):
    """Round in which this pair would match under D-20: 1 = interest + year, 2 = interest, 3 = no common interest."""
    if shared and serves_year:
        return 1
    return 2 if shared else 3


def _reasons_from_current_data(profile, advisor):
    """Only for an advisor that was set without a matching run (seed or demo data): derive the reasons."""
    shared = sorted(set(profile.interests.all()) & set(advisor.interests.all()), key=lambda i: i.name)
    same_department = profile.department_id == advisor.department_id
    serves_year = profile.year in (advisor.served_years or [])
    score = (matching_batch.POINTS_PER_SHARED_INTEREST * len(shared)
             + (matching_batch.POINTS_SAME_DEPARTMENT if same_department else 0)
             + (matching_batch.POINTS_SERVES_YEAR if serves_year else 0))
    return {
        "round": _round_for(shared, serves_year), "score": score,
        "commonInterests": [interest_dict(i) for i in shared],
        "sameDepartment": same_department, "servesStudentYear": serves_year,
    }, profile.created_at


def get_my_advisor(user):
    """getMyAdvisor: the student's advisor, when it was assigned and why (FR-20, FR-21)."""
    profile = (StudentProfile.objects.select_related("advisor__user", "advisor__department")
               .prefetch_related("advisor__interests", "interests").filter(user=user).first())
    if profile is None or profile.advisor_id is None:
        raise NotMatchedYet()
    advisor = profile.advisor
    result = (MatchingResult.objects.select_related("run").filter(student=profile, advisor=advisor)
              .order_by("-run__started_at").first())
    if result is None or result.round is None:
        reasons, assigned_at = _reasons_from_current_data(profile, advisor)
    else:
        reasons = {
            "round": result.round, "score": result.score or 0,
            "commonInterests": [interest_dict(i) for i in result.shared_interests.all()],
            "sameDepartment": result.same_department, "servesStudentYear": result.serves_student_year,
        }
        assigned_at = result.run.finished_at or result.run.started_at
    return {"advisor": advisor_dict(advisor), "assignedAt": _iso(assigned_at), "matchReasons": reasons}
