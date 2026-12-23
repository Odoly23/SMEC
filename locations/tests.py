from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Building, Location


class LocationTestCase(TestCase):
    def setUp(self):
        self.password = "a-long-test-password-123"  # test fixture only
        self.user = get_user_model().objects.create_user(username="manager1", password=self.password, role="manager")
        self.client.force_login(self.user)
        self.location = Location.objects.create(name="Campus Dili", address="Rua Central 1")

    def use_language(self, code):
        self.client.post(reverse("main:change_language"), {"language": code, "next": "/"})

    def create_building(self, location=None, code="A1", name="Block A"):
        return Building.objects.create(location=location or self.location, code=code, name=name)


class AccessTests(LocationTestCase):
    def test_anonymous_user_is_redirected_to_login(self):
        self.client.logout()
        response = self.client.get(reverse("locations:list"))
        self.assertRedirects(response, f"{reverse('users:login')}?next={reverse('locations:list')}")

    def test_logged_in_user_can_view_list(self):
        response = self.client.get(reverse("locations:list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Campus Dili")

    def test_navbar_shows_locations_link_when_logged_in(self):
        response = self.client.get(reverse("main:home"))
        self.assertContains(response, reverse("locations:list"))


class LocationCrudTests(LocationTestCase):
    def test_create_location_with_default_timezone(self):
        response = self.client.post(
            reverse("locations:create"),
            {"name": "Campus Baucau", "address": "", "timezone": "Asia/Dili", "is_active": "on"},
        )
        created = Location.objects.get(name="Campus Baucau")
        self.assertRedirects(response, created.get_absolute_url())
        self.assertEqual(created.timezone, "Asia/Dili")
        self.assertTrue(created.is_active)

    def test_invalid_timezone_is_rejected(self):
        self.use_language("en")
        response = self.client.post(
            reverse("locations:create"),
            {"name": "Bad zone", "address": "", "timezone": "Mars/Olympus", "is_active": "on"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Enter a valid time zone, for example Asia/Dili.")
        self.assertFalse(Location.objects.filter(name="Bad zone").exists())

    def test_update_location(self):
        self.client.post(
            reverse("locations:update", args=[self.location.pk]),
            {"name": "Campus Dili Norte", "address": "Rua Norte", "timezone": "Asia/Dili", "is_active": "on"},
        )
        self.location.refresh_from_db()
        self.assertEqual(self.location.name, "Campus Dili Norte")

    def test_deactivate_location_keeps_record(self):
        self.client.post(
            reverse("locations:update", args=[self.location.pk]),
            {"name": self.location.name, "address": "", "timezone": "Asia/Dili"},
        )
        self.location.refresh_from_db()
        self.assertFalse(self.location.is_active)
        self.assertTrue(Location.objects.filter(pk=self.location.pk).exists())

    def test_search_filters_by_name_and_address(self):
        Location.objects.create(name="Campus Ermera", address="Ermera road")
        response = self.client.get(reverse("locations:list"), {"q": "ermera"})
        self.assertContains(response, "Campus Ermera")
        self.assertNotContains(response, "Campus Dili")

    def test_empty_search_result_message(self):
        self.use_language("en")
        response = self.client.get(reverse("locations:list"), {"q": "nothing-matches-this"})
        self.assertContains(response, "No locations match your search.")

    def test_location_without_buildings_can_be_deleted(self):
        response = self.client.post(reverse("locations:delete", args=[self.location.pk]))
        self.assertRedirects(response, reverse("locations:list"))
        self.assertFalse(Location.objects.filter(pk=self.location.pk).exists())

    def test_location_with_buildings_cannot_be_deleted(self):
        self.use_language("en")
        self.create_building()
        response = self.client.post(reverse("locations:delete", args=[self.location.pk]), follow=True)
        self.assertTrue(Location.objects.filter(pk=self.location.pk).exists())
        self.assertContains(response, "This location cannot be deleted because it still has buildings.")

    def test_detail_lists_buildings(self):
        self.create_building(code="B2", name="Library")
        response = self.client.get(self.location.get_absolute_url())
        self.assertContains(response, "Library")
        self.assertContains(response, "B2")


class BuildingCrudTests(LocationTestCase):
    def test_create_building_under_location(self):
        response = self.client.post(
            reverse("locations:building_create", args=[self.location.pk]),
            {"name": "Block A", "code": "A1", "is_active": "on"},
        )
        self.assertRedirects(response, self.location.get_absolute_url())
        self.assertEqual(self.location.buildings.count(), 1)

    def test_building_code_must_be_unique_within_location(self):
        self.use_language("en")
        self.create_building(code="A1")
        response = self.client.post(
            reverse("locations:building_create", args=[self.location.pk]),
            {"name": "Duplicate", "code": "A1", "is_active": "on"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.location.buildings.filter(code="A1").count(), 1)
        self.assertContains(response, "A building with this code already exists in this location.")

    def test_same_building_code_allowed_in_another_location(self):
        other = Location.objects.create(name="Campus Ermera")
        self.create_building(code="A1")
        response = self.client.post(
            reverse("locations:building_create", args=[other.pk]),
            {"name": "Block A", "code": "A1", "is_active": "on"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Building.objects.filter(code="A1").count(), 2)

    def test_update_building(self):
        building = self.create_building()
        self.client.post(
            reverse("locations:building_update", args=[building.pk]),
            {"name": "Block Alpha", "code": "A1", "is_active": "on"},
        )
        building.refresh_from_db()
        self.assertEqual(building.name, "Block Alpha")

    def test_delete_building(self):
        building = self.create_building()
        response = self.client.post(reverse("locations:building_delete", args=[building.pk]))
        self.assertRedirects(response, self.location.get_absolute_url())
        self.assertFalse(Building.objects.filter(pk=building.pk).exists())

    def test_building_page_for_missing_location_returns_404(self):
        response = self.client.get(reverse("locations:building_create", args=[99999]))
        self.assertEqual(response.status_code, 404)


class LocationTranslationTests(LocationTestCase):
    def test_list_is_in_tetun_by_default(self):
        response = self.client.get(reverse("locations:list"))
        self.assertEqual(response["Content-Language"], "tet")
        self.assertContains(response, "Lokalizasaun")

    def test_list_follows_selected_language(self):
        self.client.post(reverse("main:change_language"), {"language": "pt", "next": "/"})
        response = self.client.get(reverse("locations:list"))
        self.assertContains(response, "Localizações")
        self.assertContains(response, "Nova localização")
