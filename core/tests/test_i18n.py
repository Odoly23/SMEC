import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import translation
from django.utils.translation import gettext

LOCALE_DIR = Path(settings.BASE_DIR) / "locale"
QUOTED_RE = re.compile(r'^"(.*)"$')


def _unquote(text: str) -> str:
    return text.replace('\\"', '"').replace("\\n", "\n").replace("\\\\", "\\")


def read_po_pairs(path: Path) -> dict[str, str]:
    """Return {msgid: msgstr} from a .po file.

    Handles multi-line (wrapped) msgid/msgstr values, as written by makemessages.
    The header entry (empty msgid) is skipped.
    """
    pairs: dict[str, str] = {}
    field = None
    msgid_parts: list[str] = []
    msgstr_parts: list[str] = []

    def flush():
        if field is not None:
            msgid = "".join(msgid_parts)
            if msgid:
                pairs[msgid] = "".join(msgstr_parts)

    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("msgid "):
            flush()
            field = "msgid"
            msgid_parts = [_unquote(QUOTED_RE.match(line[6:].strip()).group(1))]
            msgstr_parts = []
        elif line.startswith("msgstr "):
            field = "msgstr"
            msgstr_parts = [_unquote(QUOTED_RE.match(line[7:].strip()).group(1))]
        elif line.startswith('"') and field is not None:
            value = _unquote(QUOTED_RE.match(line).group(1))
            (msgid_parts if field == "msgid" else msgstr_parts).append(value)
    flush()
    return pairs


class DefaultLanguageTests(TestCase):
    def test_first_visit_is_tetun_even_with_english_browser(self):
        response = self.client.get(reverse("core:home"), HTTP_ACCEPT_LANGUAGE="en-US,en;q=0.9")
        self.assertEqual(response["Content-Language"], "tet")
        self.assertContains(response, "Painel")

    def test_html_lang_attribute_is_tetun(self):
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, '<html lang="tet">')

    def test_default_language_setting_is_tetun(self):
        self.assertEqual(settings.LANGUAGE_CODE, "tet")
        self.assertEqual(settings.TIME_ZONE, "Asia/Dili")
        self.assertTrue(settings.USE_TZ)
        codes = [code for code, _ in settings.LANGUAGES]
        self.assertEqual(codes, ["tet", "id", "en", "pt"])


class LanguageSelectionTests(TestCase):
    def switch(self, code, next_url=None):
        data = {"language": code, "next": next_url or reverse("core:home")}
        return self.client.post(reverse("core:change_language"), data)

    def test_select_indonesian(self):
        self.switch("id")
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response["Content-Language"], "id")
        self.assertContains(response, "Dasbor")

    def test_select_english(self):
        self.switch("en")
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response["Content-Language"], "en")
        self.assertContains(response, "Dashboard")

    def test_select_portuguese(self):
        self.switch("pt")
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response["Content-Language"], "pt")
        self.assertContains(response, "Painel")
        self.assertContains(response, "Visão geral")

    def test_language_cookie_is_persisted(self):
        response = self.switch("pt")
        self.assertEqual(response.cookies[settings.LANGUAGE_COOKIE_NAME].value, "pt")
        # Subsequent requests use the cookie without any Accept-Language header.
        follow_up = self.client.get(reverse("core:home"))
        self.assertEqual(follow_up["Content-Language"], "pt")

    def test_switch_preserves_current_page_and_filters(self):
        next_url = reverse("core:home") + "?range=7d&site=1"
        response = self.switch("id", next_url=next_url)
        self.assertRedirects(response, next_url, fetch_redirect_response=False)

    def test_unsupported_language_is_rejected(self):
        response = self.client.post(
            reverse("core:change_language"), {"language": "fr", "next": "/"}
        )
        self.assertEqual(response.status_code, 400)
        self.assertNotIn(settings.LANGUAGE_COOKIE_NAME, response.cookies)

    def test_language_switch_requires_post(self):
        response = self.client.get(reverse("core:change_language"))
        self.assertEqual(response.status_code, 405)

    def test_switcher_is_csrf_protected(self):
        client = self.client_class(enforce_csrf_checks=True)
        response = client.post(
            reverse("core:change_language"), {"language": "en", "next": "/"}
        )
        self.assertEqual(response.status_code, 403)


class AuthenticatedPreferenceTests(TestCase):
    def setUp(self):
        self.password = "a-long-test-password-123"
        self.user = get_user_model().objects.create_user(
            username="operator1", password=self.password
        )

    def login(self):
        self.assertTrue(self.client.login(username="operator1", password=self.password))

    def test_switching_language_while_logged_in_saves_preference(self):
        self.login()
        self.client.post(reverse("core:change_language"), {"language": "en", "next": "/"})
        self.user.refresh_from_db()
        self.assertEqual(self.user.preferred_language, "en")

    def test_preference_overrides_cookie_after_login(self):
        self.user.preferred_language = "pt"
        self.user.save(update_fields=["preferred_language"])
        # Cookie says Indonesian (e.g. set on a shared computer); account wins.
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "id"
        self.login()
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response["Content-Language"], "pt")
        self.assertContains(response, "Bem-vindo(a), operator1.")

    def test_language_switch_after_login_updates_interface(self):
        self.login()
        self.client.post(reverse("core:change_language"), {"language": "id", "next": "/"})
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "Selamat datang, operator1.")

    def test_anonymous_user_without_preference_uses_cookie_then_default(self):
        self.assertEqual(self.client.get(reverse("core:home"))["Content-Language"], "tet")
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "en"
        self.assertEqual(self.client.get(reverse("core:home"))["Content-Language"], "en")


class TranslatedInterfaceTests(TestCase):
    def test_login_page_is_translated(self):
        response = self.client.get(reverse("accounts:login"))
        self.assertContains(response, "Tama sistema")
        self.assertContains(response, "Uza-na&#x27;in")  # Username label, HTML-escaped

    def test_validation_messages_are_translated(self):
        response = self.client.post(
            reverse("accounts:login"), {"username": "nobody", "password": "wrong"}
        )
        self.assertContains(response, "Favor hatama uza-na&#x27;in no pasaword ne&#x27;ebé loos.")

    def test_validation_messages_follow_selected_language(self):
        self.client.post(reverse("core:change_language"), {"language": "en", "next": "/"})
        response = self.client.post(
            reverse("accounts:login"), {"username": "nobody", "password": "wrong"}
        )
        self.assertContains(response, "Please enter a correct username and password.")

    def test_navbar_and_dashboard_are_translated(self):
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "Tama sistema")  # anonymous navbar button
        self.assertContains(response, "Hili lian")  # language switcher label

    def test_javascript_catalog_is_translated(self):
        response = self.client.get(reverse("javascript-catalog"))
        self.assertEqual(response.status_code, 200)
        # The catalog is served as JavaScript source, so non-ASCII characters are escaped.
        self.assertContains(response, 'Loading\\u2026": "Karga\\u2026"')
        self.assertContains(response, "Iha problema. Favor koko fali.")

    def test_javascript_catalog_follows_language(self):
        self.client.post(reverse("core:change_language"), {"language": "id", "next": "/"})
        response = self.client.get(reverse("javascript-catalog"))
        self.assertContains(response, 'Loading\\u2026": "Memuat\\u2026"')


class TranslationCatalogTests(TestCase):
    """Missing translation detection and fallback behaviour."""

    def test_every_source_message_has_a_translation_in_each_language(self):
        source = read_po_pairs(LOCALE_DIR / "en" / "LC_MESSAGES" / "django.po")
        self.assertTrue(source, "English source catalog should not be empty")
        for lang in ["tet", "id", "pt"]:
            translated = read_po_pairs(LOCALE_DIR / lang / "LC_MESSAGES" / "django.po")
            missing = [msgid for msgid in source if not translated.get(msgid)]
            self.assertEqual(missing, [], f"Missing {lang} translations: {missing}")

    def test_javascript_catalog_has_no_missing_translations(self):
        source = read_po_pairs(LOCALE_DIR / "en" / "LC_MESSAGES" / "djangojs.po")
        for lang in ["tet", "id", "pt"]:
            translated = read_po_pairs(LOCALE_DIR / lang / "LC_MESSAGES" / "djangojs.po")
            missing = [msgid for msgid in source if not translated.get(msgid)]
            self.assertEqual(missing, [], f"Missing {lang} JS translations: {missing}")

    def test_untranslated_string_falls_back_to_source(self):
        # Held in a variable so makemessages does not extract it into the catalogs.
        untranslated = "A string that has no translation yet"
        with translation.override("tet"):
            self.assertEqual(gettext(untranslated), untranslated)

    def test_compiled_catalogs_exist_for_all_languages(self):
        for lang in ["tet", "id", "en", "pt"]:
            self.assertTrue((LOCALE_DIR / lang / "LC_MESSAGES" / "django.mo").exists(), lang)
            self.assertTrue((LOCALE_DIR / lang / "LC_MESSAGES" / "djangojs.mo").exists(), lang)
