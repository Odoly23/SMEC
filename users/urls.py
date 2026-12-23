from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from .forms import LoginForm, SMECPasswordChangeForm
from .views import ThrottledLoginView

app_name = "users"

urlpatterns = [
    path(
        "login/",
        ThrottledLoginView.as_view(
            template_name="auth/login.html",
            authentication_form=LoginForm,
        ),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path(
        "password/change/",
        auth_views.PasswordChangeView.as_view(
            template_name="auth/change_password.html",
            form_class=SMECPasswordChangeForm,
            success_url=reverse_lazy("users:password_change_done"),
        ),
        name="password_change",
    ),
    path(
        "password/change/done/",
        auth_views.PasswordChangeDoneView.as_view(template_name="auth/change_password_done.html"),
        name="password_change_done",
    ),
]
