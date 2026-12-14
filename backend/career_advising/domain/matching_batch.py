"""Weekly batch matching (D-20, FR-14..FR-19). Pure Python: no Django imports, fully unit-testable.

Scoring (GPA is never used):
    score = 2 x shared interests + 1 if same department + 1 if the advisor serves the student's year

For each waiting student, among advisors with free quota that are not excluded:
    Round 1  advisors who serve the student's year AND share >= 1 interest; highest score first
    Round 2  the year condition is dropped (still >= 1 shared interest)
    Round 3  interests are ignored; advisors of the student's department are preferred, then the one
             with the most free quota; ties are broken randomly with a seed (fixed in tests)
Ties in rounds 1 and 2: fewer current students first, then lowest advisor id.
Students are processed in order of fewest candidate advisors first, then by registration time.
Student counts are updated during the run, so the quota is never exceeded.

The same engine serves a change request (FR-38): run it for one student with the old advisor excluded.
"""
import random
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Dict, FrozenSet, Iterable, List, Mapping, Optional
from zoneinfo import ZoneInfo

from .errors import InvalidProfile

POINTS_PER_SHARED_INTEREST = 2
POINTS_SAME_DEPARTMENT = 1
POINTS_SERVES_YEAR = 1
MIN_INTERESTS, MAX_INTERESTS = 1, 5          # D-25: at most 5 per user (the administrator can change it, FR-10)
YEARS = (1, 2, 3, 4)

RUN_TIMEZONE = ZoneInfo("Europe/Istanbul")
RUN_WEEKDAY, RUN_HOUR = 6, 22                # Sunday (Monday = 0), 22:00


@dataclass(frozen=True)
class StudentInput:
    id: object
    year: int
    department_id: object
    interests: FrozenSet
    registered_at: datetime                  # tie-break for the processing order (FR-18)


@dataclass(frozen=True)
class AdvisorInput:
    id: object
    interests: FrozenSet
    department_id: object
    served_years: FrozenSet
    current_students: int
    quota: int

    @property
    def free_quota(self) -> int:
        return self.quota - self.current_students


@dataclass(frozen=True)
class Assignment:
    student_id: object
    advisor_id: Optional[object]             # None -> the student stays "waiting for match" (FR-19)
    round: Optional[int] = None              # 1..3, None when waiting
    score: Optional[int] = None
    shared_interests: FrozenSet = field(default_factory=frozenset)
    same_department: bool = False
    serves_student_year: bool = False

    @property
    def matched(self) -> bool:
        return self.advisor_id is not None


def validate_student(student: StudentInput, max_interests: int = MAX_INTERESTS) -> None:
    if student.year not in YEARS:
        raise InvalidProfile("The year must be between 1 and 4.")
    if not (MIN_INTERESTS <= len(student.interests) <= max_interests):
        raise InvalidProfile(f"Choose between {MIN_INTERESTS} and {max_interests} interests.")


def score(student: StudentInput, advisor: AdvisorInput) -> int:
    total = POINTS_PER_SHARED_INTEREST * len(student.interests & advisor.interests)
    if student.department_id is not None and student.department_id == advisor.department_id:
        total += POINTS_SAME_DEPARTMENT
    if student.year in advisor.served_years:
        total += POINTS_SERVES_YEAR
    return total


def _free(advisors: Iterable[AdvisorInput], excluded: FrozenSet) -> List[AdvisorInput]:
    return [a for a in advisors if a.free_quota > 0 and a.id not in excluded]


def _pick_by_interest(student, pool, require_year):
    candidates = [a for a in pool if student.interests & a.interests and (not require_year or student.year in a.served_years)]
    if not candidates:
        return None
    return min(candidates, key=lambda a: (-score(student, a), a.current_students, str(a.id)))


def _pick_round_three(student, pool, rng):
    if not pool:
        return None
    same_dept = [a for a in pool if student.department_id is not None and a.department_id == student.department_id]
    pool = same_dept or pool
    most = max(a.free_quota for a in pool)
    best = sorted((a for a in pool if a.free_quota == most), key=lambda a: str(a.id))
    return best[0] if len(best) == 1 else rng.choice(best)


def _assignment(student, advisor, round_no):
    return Assignment(
        student_id=student.id, advisor_id=advisor.id, round=round_no, score=score(student, advisor),
        shared_interests=student.interests & advisor.interests,
        same_department=student.department_id is not None and student.department_id == advisor.department_id,
        serves_student_year=student.year in advisor.served_years,
    )


def candidate_count(student: StudentInput, advisors: Iterable[AdvisorInput], excluded: FrozenSet = frozenset()) -> int:
    """Advisors with free quota that share at least one interest: how constrained the student is (FR-18)."""
    return sum(1 for a in _free(advisors, excluded) if student.interests & a.interests)


def processing_order(students, advisors, excluded_by_student: Mapping) -> List[StudentInput]:
    advisors = list(advisors)
    return sorted(students, key=lambda s: (candidate_count(s, advisors, frozenset(excluded_by_student.get(s.id, ()))),
                                           s.registered_at, str(s.id)))


def run_matching(students: Iterable[StudentInput], advisors: Iterable[AdvisorInput],
                 excluded_by_student: Optional[Mapping] = None, seed: int = 0,
                 max_interests: int = MAX_INTERESTS) -> List[Assignment]:
    """One batch over the given waiting students. Returns one Assignment per student, in processing order."""
    excluded_by_student = excluded_by_student or {}
    students = list(students)
    for s in students:
        validate_student(s, max_interests)
    state: Dict[object, AdvisorInput] = {a.id: a for a in advisors}
    rng = random.Random(seed)
    results: List[Assignment] = []
    for student in processing_order(students, state.values(), excluded_by_student):
        pool = _free(state.values(), frozenset(excluded_by_student.get(student.id, ())))
        chosen, round_no = _pick_by_interest(student, pool, True), 1
        if chosen is None:
            chosen, round_no = _pick_by_interest(student, pool, False), 2
        if chosen is None:
            chosen, round_no = _pick_round_three(student, pool, rng), 3
        if chosen is None:
            results.append(Assignment(student_id=student.id, advisor_id=None))
            continue
        state[chosen.id] = replace(chosen, current_students=chosen.current_students + 1)
        results.append(_assignment(student, chosen, round_no))
    return results


def rematch_student(student: StudentInput, advisors: Iterable[AdvisorInput], old_advisor_id,
                    seed: int = 0) -> Assignment:
    """Approved change request (D-21, FR-38): the old advisor is excluded. If no other advisor has free
    quota the result is unmatched and the caller leaves the student with the current advisor."""
    return run_matching([student], advisors, {student.id: {old_advisor_id}}, seed)[0]


def next_scheduled_run(now: datetime) -> datetime:
    """The next Sunday 22:00 Europe/Istanbul strictly after `now` (shown to waiting students, FR-21)."""
    local = now.astimezone(RUN_TIMEZONE)
    candidate = local.replace(hour=RUN_HOUR, minute=0, second=0, microsecond=0)
    candidate += timedelta(days=(RUN_WEEKDAY - local.weekday()) % 7)
    if candidate <= local:
        candidate += timedelta(days=7)
    return candidate
