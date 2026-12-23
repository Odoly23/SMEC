from django.conf import settings
from django.utils import translation


def languages(request):
    """Expose supported languages and the active one to templates."""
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


def organization(request):
    """Organization name, office, phones, emails, and the social links that are filled in."""
    org = settings.ORGANIZATION
    social = [(name, url) for name, url in org["social"].items() if url]
    return {"smec_org": org, "smec_social": social}
