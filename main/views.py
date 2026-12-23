from django.conf import settings
from django.contrib.auth import get_user_model
from django.http import HttpResponseBadRequest
from django.shortcuts import render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST
from django.views.i18n import set_language

SUPPORTED_LANGUAGE_CODES = {code for code, _name in settings.LANGUAGES}


def home(request):
    return render(request, "home/home.html")


@require_POST
def change_language(request):
    """Switch the interface language and remember the choice.

    Wraps Django's set_language view (validates the "next" URL and sets the
    cookie). For logged-in users the choice is also saved on the account.
    """
    code = request.POST.get("language", "")
    if code not in SUPPORTED_LANGUAGE_CODES:
        return HttpResponseBadRequest(_("Unsupported language."))

    response = set_language(request)

    if request.user.is_authenticated and response.status_code in (301, 302, 303):
        get_user_model().objects.filter(pk=request.user.pk).update(preferred_language=code)

    return response


def permission_denied(request, exception=None):
    return render(request, "home/403.html", status=403)


def page_not_found(request, exception=None):
    return render(request, "home/404.html", status=404)


def server_error(request):
    return render(request, "home/500.html", status=500)
