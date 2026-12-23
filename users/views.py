from django.contrib.auth import views as auth_views
from django.utils.translation import gettext as _

from . import throttle


class ThrottledLoginView(auth_views.LoginView):
    """LoginView that refuses a (username, IP) pair after repeated failures."""

    def post(self, request, *args, **kwargs):
        self.throttle_username = request.POST.get("username", "")
        self.throttle_ip = request.META.get("REMOTE_ADDR", "")
        if throttle.is_locked(self.throttle_username, self.throttle_ip):
            form = self.get_form()
            form.add_error(None, _("Too many failed sign-in attempts. Try again in 15 minutes."))
            response = self.render_to_response(self.get_context_data(form=form))
            response.status_code = 429
            return response
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        throttle.reset(self.throttle_username, self.throttle_ip)
        return super().form_valid(form)

    def form_invalid(self, form):
        throttle.record_failure(self.throttle_username, self.throttle_ip)
        return super().form_invalid(form)
