from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from locations.models import Building, Location

from .models import Machine, MachineStatus

User = get_user_model()


class MachineTestCase(TestCase):
    def setUp(self):
        self.password = "a-long-test-password-123"  # test fixture only
        self.user = User.objects.create_user(username="manager1", password=self.password, role="manager")
        self.client.force_login(self.user)
        self.technician = User.objects.create_user(username="tech1", password=self.password, role="technician")
        self.operator = User.objects.create_user(username="op1", password=self.password, role="operator")
        self.location = Location.objects.create(name="Campus Dili")
        self.building = Building.objects.create(location=self.location, code="A1", name="Bloku A")
        self.other_building = Building.objects.create(location=self.location, code="B2", name="Bloku B")

    def use_language(self, code):
        self.client.post(reverse("main:change_language"), {"language": code, "next": "/"})

    def form_data(self, **overrides):
        data = {
            "name": "Generator 1",
            "building": self.building.pk,
            "machine_type": "generator",
            "rated_power_kw": "250.00",
            "status": "running",
            "installed_at": "2025-03-01",
            "technicians": [self.technician.pk],
        }
        data.update(overrides)
        return data

    def create_machine(self, **overrides):
        data = self.form_data(**overrides)
        data.pop("technicians")
        machine = Machine.objects.create(
            building_id=data["building"],
            name=data["name"],
            machine_type=data["machine_type"],
            rated_power_kw=data["rated_power_kw"],
            status=data["status"],
        )
        machine.technicians.set([self.technician])
        return machine


class AccessTests(MachineTestCase):
    def test_anonymous_user_is_redirected_to_login(self):
        self.client.logout()
        response = self.client.get(reverse("machines:list"))
        self.assertRedirects(response, f"{reverse('users:login')}?next={reverse('machines:list')}")

    def test_navbar_shows_machines_link(self):
        response = self.client.get(reverse("main:home"))
        self.assertContains(response, reverse("machines:list"))


class MachineCrudTests(MachineTestCase):
    def test_create_machine_with_technician(self):
        response = self.client.post(reverse("machines:create"), self.form_data())
        machine = Machine.objects.get(name="Generator 1")
        self.assertRedirects(response, machine.get_absolute_url())
        self.assertEqual(list(machine.technicians.all()), [self.technician])
        self.assertEqual(machine.location, self.location)

    def test_zero_power_is_rejected(self):
        response = self.client.post(reverse("machines:create"), self.form_data(rated_power_kw="0"))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Machine.objects.exists())

    def test_operator_cannot_be_assigned_as_technician(self):
        response = self.client.post(
            reverse("machines:create"),
            self.form_data(technicians=[self.operator.pk]),
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Machine.objects.exists())

    def test_duplicate_name_in_same_building_is_rejected(self):
        self.create_machine(name="Pump 1")
        response = self.client.post(
            reverse("machines:create"),
            self.form_data(name="Pump 1", machine_type="pump"),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Machine.objects.filter(name="Pump 1").count(), 1)

    def test_same_name_allowed_in_another_building(self):
        self.create_machine(name="Pump 1")
        response = self.client.post(
            reverse("machines:create"),
            self.form_data(name="Pump 1", building=self.other_building.pk),
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Machine.objects.filter(name="Pump 1").count(), 2)

    def test_update_status(self):
        machine = self.create_machine()
        self.client.post(
            reverse("machines:update", args=[machine.pk]),
            self.form_data(status=MachineStatus.FAULT),
        )
        machine.refresh_from_db()
        self.assertEqual(machine.status, MachineStatus.FAULT)

    def test_delete_machine(self):
        machine = self.create_machine()
        response = self.client.post(reverse("machines:delete", args=[machine.pk]))
        self.assertRedirects(response, reverse("machines:list"))
        self.assertFalse(Machine.objects.filter(pk=machine.pk).exists())

    def test_building_with_machines_cannot_be_deleted(self):
        self.use_language("en")
        self.create_machine()
        response = self.client.post(reverse("locations:building_delete", args=[self.building.pk]), follow=True)
        self.assertTrue(Building.objects.filter(pk=self.building.pk).exists())
        self.assertContains(response, "This building cannot be deleted because other records still use it.")

    def test_detail_shows_technicians_and_location(self):
        machine = self.create_machine()
        response = self.client.get(machine.get_absolute_url())
        self.assertContains(response, "tech1")
        self.assertContains(response, self.location.name)


class MachineListTests(MachineTestCase):
    def setUp(self):
        super().setUp()
        self.running = self.create_machine(name="Gen A", status="running")
        self.fault = self.create_machine(name="Pump B", status="fault", machine_type="pump")
        self.elsewhere = Machine.objects.create(
            building=Location.objects.create(name="Campus Ermera").buildings.create(code="E1", name="Blk"),
            name="Chiller C",
            rated_power_kw=40,
            status="idle",
        )

    def test_filter_by_status(self):
        response = self.client.get(reverse("machines:list"), {"status": "fault"})
        self.assertContains(response, "Pump B")
        self.assertNotContains(response, "Gen A")

    def test_filter_by_location(self):
        response = self.client.get(reverse("machines:list"), {"location": self.elsewhere.location.pk})
        self.assertContains(response, "Chiller C")
        self.assertNotContains(response, "Gen A")

    def test_search_by_name(self):
        response = self.client.get(reverse("machines:list"), {"q": "chiller"})
        self.assertContains(response, "Chiller C")
        self.assertNotContains(response, "Pump B")

    def test_empty_filter_result_message(self):
        self.use_language("en")
        response = self.client.get(reverse("machines:list"), {"q": "nothing-matches-this"})
        self.assertContains(response, "No machines match your filters.")

    def test_invalid_status_filter_is_ignored(self):
        response = self.client.get(reverse("machines:list"), {"status": "bogus"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Gen A")


class MachineTranslationTests(MachineTestCase):
    def test_list_is_in_tetun_by_default(self):
        response = self.client.get(reverse("machines:list"))
        self.assertEqual(response["Content-Language"], "tet")
        self.assertContains(response, "Mesin")

    def test_status_label_follows_language(self):
        self.create_machine(name="Gen X", status="maintenance")
        self.use_language("en")
        response = self.client.get(reverse("machines:list"))
        self.assertContains(response, "Under maintenance")
