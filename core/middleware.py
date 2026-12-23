from django.conf import settings
from django.middleware.locale import LocaleMiddleware
from django.utils import translation
from django.utils.cache import patch_vary_headers


class SMECLocaleMiddleware(LocaleMiddleware):
    """Select the interface language for each request.

    Priority (highest first):
      1. Preference saved on the authenticated user's account.
      2. Language cookie set by the language switcher.
      3. settings.LANGUAGE_CODE (Tetun, "tet").

    The browser's Accept-Language header is intentionally ignored, so first-time
    visitors always see Tetun until they choose another language.
    """

    def process_request(self, request):
        language = self.resolve_language(request)
        translation.activate(language)
        request.LANGUAGE_CODE = language

    def process_response(self, request, response):
        response = super().process_response(request, response)
        # The response depends on the cookie and user preference, not on Accept-Language.
        patch_vary_headers(response, ("Cookie",))
        return response

    @staticmethod
    def resolve_language(request):
        supported = {code for code, _name in settings.LANGUAGES}

        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            preferred = getattr(user, "preferred_language", "")
            if preferred in supported:
                return preferred

        cookie_value = request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME, "")
        if cookie_value in supported:
            return cookie_value

        return settings.LANGUAGE_CODE
