from rest_framework.permissions import BasePermission


class HasRole(BasePermission):
    """DRF permission: the view sets allowed_roles = [Role.X, ...]."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        allowed_roles = getattr(view, "allowed_roles", None)
        return allowed_roles is None or user.role in allowed_roles
