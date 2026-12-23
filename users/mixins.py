from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied

from .models import Role

# Who may change the asset register: machines, locations, buildings, devices, sensors and device keys.
MANAGE_ROLES = [Role.ADMINISTRATOR, Role.MANAGER]


class RoleRequiredMixin(LoginRequiredMixin):
    """Signed-in users whose role is not in allowed_roles get 403.

    Anonymous users are sent to the login page first, as LoginRequiredMixin does.
    The default is an empty list, so a view that forgets to set allowed_roles refuses everyone.
    """

    allowed_roles = []

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and request.user.role not in self.allowed_roles:
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)
