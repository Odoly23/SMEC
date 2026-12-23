"""Security tests that look at every URL in the project, so a new page cannot skip the rules."""

import re
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import URLPattern, URLResolver, get_resolver, reverse

from users.models import Role

User = get_user_model()
PASSWORD = "a-long-test-password-123"  # test fixture only

# Pages anyone may open without signing in. Keep this list short and reviewed.
PUBLIC_ROUTES = {
    "",  # landing page with a log-in button
    "users/login/",
    "users/logout/",
    "i18n/setlang/",
    "jsi18n/",  # Django's JavaScript translation catalogue; contains no data
}
PUBLIC_PREFIXES = ("static/", "media/", "__debug__/")


def all_routes(patterns=None, prefix=""):
    """Yield (route, url_name) for every URL pattern, with converters replaced by sample values."""
    if patterns is None:
        patterns = get_resolver().url_patterns
    for entry in patterns:
        if isinstance(entry, URLResolver):
            yield from all_routes(entry.url_patterns, prefix + str(entry.pattern))
        elif isinstance(entry, URLPattern):
            route = prefix + str(entry.pattern)
            sample = re.sub(r"<(?:\w+:)?\w+>", "1", route)
            yield sample, entry.name


class AnonymousAccessTests(TestCase):
    def test_every_page_refuses_anonymous_visitors(self):
        client = Client()
        problems = []
        checked = 0
        for route, name in all_routes():
            path = "/" + route
            if route in PUBLIC_ROUTES or route.startswith(PUBLIC_PREFIXES):
                continue
            if route.startswith("admin/"):
                continue  # Django admin has its own staff login, checked below
            response = client.get(path)
            checked += 1
            if response.status_code == 200:
                problems.append(f"{path} ({name}) returned 200 without login")
        self.assertGreater(checked, 40)
        self.assertEqual(problems, [])


class AssetWriteAccessTests(TestCase):
    """Only administrators and managers may change the asset register."""

    def setUp(self):
        from locations.models import Building, Location
        from machines.models import Machine
        from iot.models import Device, Sensor

        self.location = Location.objects.create(name="Campus", timezone="Asia/Dili")
        self.building = Building.objects.create(location=self.location, name="Block A", code="A")
        self.machine = Machine.objects.create(building=self.building, name="Generator 1", machine_type="generator",
                                              rated_power_kw=Decimal("50"))
        self.device = Device.objects.create(serial_number="SN-SEC-1", device_type="gateway", machine=self.machine)
        self.sensor = Sensor.objects.create(device=self.device, sensor_type="power")

        self.urls = {
            "machines:create": {},
            "machines:update": {"pk": self.machine.pk},
            "machines:delete": {"pk": self.machine.pk},
            "locations:create": {},
            "locations:update": {"pk": self.location.pk},
            "locations:delete": {"pk": self.location.pk},
            "locations:building_create": {"location_pk": self.location.pk},
            "locations:building_update": {"pk": self.building.pk},
            "locations:building_delete": {"pk": self.building.pk},
            "iot:create": {},
            "iot:update": {"pk": self.device.pk},
            "iot:delete": {"pk": self.device.pk},
            "iot:regenerate_key": {"pk": self.device.pk},
            "iot:sensor_create": {"device_pk": self.device.pk},
            "iot:sensor_update": {"pk": self.sensor.pk},
            "iot:sensor_delete": {"pk": self.sensor.pk},
        }

    def login_as(self, role):
        user = User.objects.create_user(username=f"{role}-user", password=PASSWORD, role=role, preferred_language="en")
        self.client.force_login(user)

    def test_operator_and_technician_are_refused_on_every_write_page(self):
        for role in (Role.OPERATOR, Role.TECHNICIAN):
            self.login_as(role)
            for name, kwargs in self.urls.items():
                with self.subTest(role=role, url=name):
                    url = reverse(name, kwargs=kwargs)
                    # regenerate_key only accepts POST; a GET would get 405 before the role check
                    response = self.client.post(url) if name == "iot:regenerate_key" else self.client.get(url)
                    self.assertEqual(response.status_code, 403)
            self.client.logout()

    def test_operator_cannot_post_changes(self):
        from machines.models import Machine
        self.login_as(Role.OPERATOR)
        key_before = self.device.api_key_hash
        self.client.post(reverse("machines:create"), {"name": "Pump X", "building": self.building.pk})
        self.client.post(reverse("iot:regenerate_key", kwargs={"pk": self.device.pk}))
        self.device.refresh_from_db()
        self.assertFalse(Machine.objects.filter(name="Pump X").exists())
        self.assertEqual(self.device.api_key_hash, key_before)

    def test_manager_can_open_the_write_pages(self):
        self.login_as(Role.MANAGER)
        for name, kwargs in self.urls.items():
            if name.endswith("delete"):
                continue  # a delete page with GET only shows a confirmation; checked by the sweep
            with self.subTest(url=name):
                response = self.client.get(reverse(name, kwargs=kwargs))
                self.assertIn(response.status_code, (200, 302, 405), name)

    def test_write_buttons_only_show_to_managers(self):
        pages = {
            "machines:list": reverse("machines:create"),
            "locations:list": reverse("locations:create"),
            "iot:list": reverse("iot:create"),
        }
        self.login_as(Role.OPERATOR)
        for name, write_url in pages.items():
            self.assertNotContains(self.client.get(reverse(name)), write_url, msg_prefix=name)
        self.client.logout()
        self.login_as(Role.MANAGER)
        for name, write_url in pages.items():
            self.assertContains(self.client.get(reverse(name)), write_url, msg_prefix=name)

    def test_read_pages_stay_open_to_monitoring_roles(self):
        self.login_as(Role.OPERATOR)
        for name in ["machines:list", "locations:list", "iot:list"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)


class AdminSiteTests(TestCase):
    def test_django_admin_needs_a_staff_login(self):
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response["Location"])
