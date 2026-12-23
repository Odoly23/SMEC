from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from . import throttle

User = get_user_model()
PASSWORD = "a-long-test-password-123"  # test fixture only


@override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "throttle-tests"}})
class LoginThrottleTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(username="ana", password=PASSWORD, preferred_language="en")
        self.other = User.objects.create_user(username="budi", password=PASSWORD, preferred_language="en")
        self.url = reverse("users:login")

    def attempt(self, username, password, ip="10.0.0.5"):
        return self.client.post(self.url, {"username": username, "password": password}, REMOTE_ADDR=ip)

    def test_wrong_password_is_refused_without_lock(self):
        response = self.attempt("ana", "wrong")
        self.assertEqual(response.status_code, 200)

    def test_locks_after_five_failures_even_with_the_right_password(self):
        for _ in range(throttle.MAX_FAILURES):
            self.attempt("ana", "wrong")
        response = self.attempt("ana", PASSWORD)
        self.assertEqual(response.status_code, 429)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_other_users_and_other_addresses_are_not_locked(self):
        for _ in range(throttle.MAX_FAILURES):
            self.attempt("ana", "wrong")
        self.assertEqual(self.attempt("budi", PASSWORD).status_code, 302)
        self.assertEqual(self.attempt("ana", PASSWORD, ip="10.0.0.9").status_code, 302)

    def test_successful_login_clears_earlier_failures(self):
        for _ in range(throttle.MAX_FAILURES - 1):
            self.attempt("ana", "wrong")
        self.assertEqual(self.attempt("ana", PASSWORD).status_code, 302)
        for _ in range(throttle.MAX_FAILURES - 1):
            self.attempt("ana", "wrong")
        self.assertEqual(self.attempt("ana", PASSWORD).status_code, 302)

    def test_username_is_not_case_sensitive_for_the_counter(self):
        for name in ["ANA", "ana", "Ana", "ana", "ana"]:
            self.attempt(name, "wrong")
        self.assertEqual(self.attempt("ana", PASSWORD).status_code, 429)

    def test_lock_expires_after_the_window(self):
        for _ in range(throttle.MAX_FAILURES):
            self.attempt("ana", "wrong")
        cache.delete(throttle._key("ana", "10.0.0.5"))  # what the timeout does after 15 minutes
        self.assertEqual(self.attempt("ana", PASSWORD).status_code, 302)

    def test_locked_message_is_shown(self):
        for _ in range(throttle.MAX_FAILURES):
            self.attempt("ana", "wrong")
        # Signed-out visitors get the default language (Tetun) unless the language cookie says otherwise.
        self.client.cookies["django_language"] = "en"
        response = self.client.post(self.url, {"username": "ana", "password": PASSWORD}, REMOTE_ADDR="10.0.0.5")
        self.assertContains(response, "Too many failed sign-in attempts", status_code=429)
