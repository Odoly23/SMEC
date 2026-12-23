"""Every role opens the pages it is meant to see, and no page fails with a server error.

Write pages (create, edit, delete) are covered by main/test_security.py. This file covers read pages,
so a role change that hides a page from someone who should see it is caught here."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from users.models import Role

User = get_user_model()
PASSWORD = "a-long-test-password-123"  # test fixture only

# Read pages that every signed-in role may open.
READ_PAGES = [
    "machines:list",
    "locations:list",
    "iot:list",
    "monitoring:list",
    "maintenance:list",
    "control:list",
    "ai:anomalies",
    "ai:forecast",
    "notifications:list",
    "notifications:settings",
    "reports:list",
    "users:password_change",
]


class RoleSmokeTests(TestCase):
    def test_every_role_opens_every_read_page(self):
        problems = []
        for role in Role.values:
            user = User.objects.create_user(username=f"smoke-{role}", password=PASSWORD, role=role, preferred_language="en")
            self.client.force_login(user)
            for name in READ_PAGES:
                response = self.client.get(reverse(name))
                if response.status_code != 200:
                    problems.append(f"{role}: {name} -> {response.status_code}")
            self.client.logout()
        self.assertEqual(problems, [])
