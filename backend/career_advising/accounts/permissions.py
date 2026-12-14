"""Role checks shared by every protected endpoint (FR-06, D-26).

Usage:  permission_classes = [IsAuthenticated, roles_required("ADMIN")]
Ownership (for example "only my own advisor's slots") stays in each service; a failed role or
ownership check must raise `Forbidden` / return 403 with the standard error body.
"""
from rest_framework.permissions import BasePermission

from ..domain.auth_rules import ADMIN, ADVISOR, STUDENT


def roles_required(*roles):
    allowed = frozenset(roles)

    class _RolesRequired(BasePermission):
        def has_permission(self, request, view):
            user = request.user
            return bool(user and user.is_authenticated and getattr(user, "role", None) in allowed)

    _RolesRequired.__name__ = "RolesRequired_" + "_".join(sorted(allowed))
    return _RolesRequired


IsStudent = roles_required(STUDENT)
IsAdvisor = roles_required(ADVISOR)
IsAdmin = roles_required(ADMIN)
