from django.conf import settings
from django.contrib.auth import get_user_model
from django.http import HttpResponseBadRequest
from django.shortcuts import render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST
from django.views.i18n import set_language

SUPPORTED_LANGUAGE_CODES = {code for code, _name in settings.LANGUAGES}


def home(request):
    return render(request, "core/home.html")


@require_POST
def change_language(request):
    """Switch the interface language and remember it.

    Wraps Django's built-in set_language view, which validates the "next" URL
    and sets the language cookie. For authenticated users, the choice is also
    stored on the account so it follows them across devices.
    """
    code = request.POST.get("language", "")
    if code not in SUPPORTED_LANGUAGE_CODES:
        return HttpResponseBadRequest(_("Unsupported language."))

    response = set_language(request)

    if request.user.is_authenticated and response.status_code in (301, 302, 303):
        get_user_model().objects.filter(pk=request.user.pk).update(preferred_language=code)

    return response
