from functools import wraps

from django.core.exceptions import PermissionDenied


def allowed_users(allowed_roles=None):
    """Only users whose role is in allowed_roles can open the view.

    Use it below @login_required, for example:

        @login_required
        @allowed_users(allowed_roles=[Role.ADMINISTRATOR, Role.MANAGER])
        def my_view(request): ...

    Other signed-in users get the 403 page.
    """
    allowed_roles = list(allowed_roles or [])

    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if request.user.role in allowed_roles:
                return view_func(request, *args, **kwargs)
            raise PermissionDenied

        return wrapper

    return decorator
