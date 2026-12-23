from django.conf import settings
from django.utils import translation


def languages(request):
    """Expose the supported languages and the active one to templates."""
    current = translation.get_language()
    names = {code: str(name) for code, name in settings.LANGUAGES}
    return {
        "smec_languages": [
            {"code": code, "name": name, "active": code == current}
            for code, name in names.items()
        ],
        "smec_current_language": current,
        "smec_current_language_name": names.get(current, current),
    }
