import copy

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from users.models import Role

User = get_user_model()
PASSWORD = "a-long-test-password-123"  # test fixture only


class OrganizationFooterTests(TestCase):
    def setUp(self):
        # English, so the assertions read the source text (the default language is Tetun).
        self.user = User.objects.create_user(
            username="op1", password=PASSWORD, role=Role.OPERATOR, preferred_language="en",
        )

    def test_footer_shows_office_phones_and_emails(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("main:home"))
        self.assertContains(response, "Funan Santalum UNIP.LDA")
        self.assertContains(response, "Delta I, Dom Aleixo, Dili, Timor-Leste")
        self.assertContains(response, 'href="tel:+67078065311"')
        self.assertContains(response, 'href="mailto:funansantalumtl@yahoo.com"')
        self.assertContains(response, 'href="mailto:m.godinho@funansantalum.tl"')

    def test_social_links_are_hidden_until_filled_in(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("main:home"))
        self.assertNotContains(response, "Social media")
        self.assertEqual(response.context["smec_social"], [])

    def test_filled_social_link_is_shown(self):
        org = copy.deepcopy(settings.ORGANIZATION)
        org["social"]["facebook"] = "https://facebook.com/example-page"
        self.client.force_login(self.user)
        with override_settings(ORGANIZATION=org):
            response = self.client.get(reverse("main:home"))
        self.assertContains(response, 'href="https://facebook.com/example-page"')
        self.assertContains(response, "Social media")
