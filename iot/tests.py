from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from locations.models import Building, Location
from machines.models import Machine

from .models import Device, DeviceStatus, Sensor, SensorType

User = get_user_model()


class IotTestCase(TestCase):
    def setUp(self):
        self.password = "a-long-test-password-123"  # test fixture only
        self.user = User.objects.create_user(username="manager1", password=self.password, role="manager")
        self.client.force_login(self.user)
        self.location = Location.objects.create(name="Campus Dili")
        self.building = Building.objects.create(location=self.location, code="A1", name="Bloku A")
        self.machine = Machine.objects.create(building=self.building, name="Jerador 1", rated_power_kw=250)

    def use_language(self, code):
        self.client.post(reverse("main:change_language"), {"language": code, "next": "/"})

    def create_device(self, serial="SN-0001", **kwargs):
        device = Device(serial_number=serial, **kwargs)
        device.api_key_hash = ""
        key = device.issue_api_key()
        device.save()
        return device, key

    def create_sensor(self, device, sensor_type=SensorType.VOLTAGE, **kwargs):
        return Sensor.objects.create(device=device, sensor_type=sensor_type, **kwargs)


class AccessTests(IotTestCase):
    def test_anonymous_user_is_redirected_to_login(self):
        self.client.logout()
        response = self.client.get(reverse("iot:list"))
        self.assertRedirects(response, f"{reverse('users:login')}?next={reverse('iot:list')}")

    def test_navbar_shows_iot_link(self):
        response = self.client.get(reverse("main:home"))
        self.assertContains(response, reverse("iot:list"))


class ApiKeyTests(IotTestCase):
    def test_creating_device_shows_key_once_and_stores_only_hash(self):
        response = self.client.post(
            reverse("iot:create"),
            {"serial_number": "SN-NEW", "device_type": "energy_meter", "protocol": "http", "status": "offline"},
        )
        device = Device.objects.get(serial_number="SN-NEW")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "no-store")
        key = response.context["key"]
        self.assertGreaterEqual(len(key), 40)
        self.assertContains(response, key)
        self.assertNotEqual(device.api_key_hash, key)
        self.assertNotIn(key, device.api_key_hash)
        self.assertTrue(device.check_api_key(key))

    def test_key_is_not_shown_on_detail_page(self):
        self.use_language("en")
        device, key = self.create_device()
        response = self.client.get(device.get_absolute_url())
        self.assertNotContains(response, key)
        self.assertContains(response, "Key issued")

    def test_wrong_key_is_rejected(self):
        device, _ = self.create_device()
        self.assertFalse(device.check_api_key("wrong-key"))
        self.assertFalse(device.check_api_key(""))

    def test_device_without_key_rejects_everything(self):
        device = Device.objects.create(serial_number="SN-NOKEY")
        self.assertFalse(device.check_api_key(""))
        self.assertFalse(device.check_api_key("anything"))

    def test_regenerate_key_invalidates_old_key(self):
        device, old_key = self.create_device()
        response = self.client.post(reverse("iot:regenerate_key", args=[device.pk]))
        device.refresh_from_db()
        new_key = response.context["key"]
        self.assertNotEqual(old_key, new_key)
        self.assertFalse(device.check_api_key(old_key))
        self.assertTrue(device.check_api_key(new_key))

    def test_regenerate_key_requires_post(self):
        device, _ = self.create_device()
        response = self.client.get(reverse("iot:regenerate_key", args=[device.pk]))
        self.assertEqual(response.status_code, 405)

    def test_disabled_device_cannot_authenticate(self):
        device, key = self.create_device(status=DeviceStatus.DISABLED)
        self.assertTrue(device.check_api_key(key))
        self.assertFalse(device.authenticate(key))

    def test_online_device_authenticates_with_valid_key(self):
        device, key = self.create_device(status=DeviceStatus.ONLINE)
        self.assertTrue(device.authenticate(key))


class DeviceCrudTests(IotTestCase):
    def test_serial_number_must_be_unique(self):
        self.create_device("SN-DUP")
        response = self.client.post(
            reverse("iot:create"),
            {"serial_number": "SN-DUP", "device_type": "gateway", "protocol": "http", "status": "offline"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Device.objects.filter(serial_number="SN-DUP").count(), 1)

    def test_device_can_be_registered_without_machine(self):
        self.client.post(
            reverse("iot:create"),
            {"serial_number": "SN-SPARE", "device_type": "gateway", "protocol": "http", "status": "offline", "machine": ""},
        )
        device = Device.objects.get(serial_number="SN-SPARE")
        self.assertIsNone(device.machine)

    def test_device_can_be_assigned_to_machine(self):
        self.client.post(
            reverse("iot:create"),
            {"serial_number": "SN-M", "device_type": "energy_meter", "protocol": "http", "status": "online", "machine": self.machine.pk},
        )
        self.assertEqual(Device.objects.get(serial_number="SN-M").machine, self.machine)

    def test_deleting_machine_keeps_device_unassigned(self):
        device, _ = self.create_device(machine=self.machine)
        self.machine.delete()
        device.refresh_from_db()
        self.assertIsNone(device.machine)

    def test_device_with_sensors_cannot_be_deleted(self):
        self.use_language("en")
        device, _ = self.create_device()
        self.create_sensor(device)
        response = self.client.post(reverse("iot:delete", args=[device.pk]), follow=True)
        self.assertTrue(Device.objects.filter(pk=device.pk).exists())
        self.assertContains(response, "This device cannot be deleted because it still has sensors.")

    def test_device_without_sensors_can_be_deleted(self):
        device, _ = self.create_device()
        response = self.client.post(reverse("iot:delete", args=[device.pk]))
        self.assertRedirects(response, reverse("iot:list"))
        self.assertFalse(Device.objects.filter(pk=device.pk).exists())

    def test_list_filters_and_search(self):
        self.create_device("SN-ONLINE", status=DeviceStatus.ONLINE)
        self.create_device("SN-OFF", status=DeviceStatus.OFFLINE)
        response = self.client.get(reverse("iot:list"), {"status": "online"})
        self.assertContains(response, "SN-ONLINE")
        self.assertNotContains(response, "SN-OFF")
        response = self.client.get(reverse("iot:list"), {"q": "off"})
        self.assertContains(response, "SN-OFF")
        self.assertNotContains(response, "SN-ONLINE")


class SensorTests(IotTestCase):
    def setUp(self):
        super().setUp()
        self.device, _ = self.create_device()

    def test_unit_follows_sensor_type(self):
        sensor = self.create_sensor(self.device, SensorType.ENERGY)
        self.assertEqual(sensor.unit, "kWh")
        sensor.sensor_type = SensorType.TEMPERATURE
        sensor.save()
        sensor.refresh_from_db()
        self.assertEqual(sensor.unit, "°C")

    def test_calibration_offset_defaults_to_zero(self):
        sensor = self.create_sensor(self.device)
        self.assertEqual(sensor.calibration_offset, 0)
        self.assertTrue(sensor.is_active)

    def test_create_sensor_through_form(self):
        response = self.client.post(
            reverse("iot:sensor_create", args=[self.device.pk]),
            {"sensor_type": "current", "calibration_offset": "0.25", "is_active": "on"},
        )
        self.assertRedirects(response, self.device.get_absolute_url())
        sensor = self.device.sensors.get()
        self.assertEqual(sensor.unit, "A")
        self.assertEqual(str(sensor.calibration_offset), "0.2500")

    def test_one_sensor_per_type_per_device(self):
        self.create_sensor(self.device, SensorType.POWER)
        response = self.client.post(
            reverse("iot:sensor_create", args=[self.device.pk]),
            {"sensor_type": "power", "calibration_offset": "0", "is_active": "on"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.device.sensors.filter(sensor_type="power").count(), 1)

    def test_same_type_allowed_on_another_device(self):
        other, _ = self.create_device("SN-0002")
        self.create_sensor(self.device, SensorType.POWER)
        self.create_sensor(other, SensorType.POWER)
        self.assertEqual(Sensor.objects.filter(sensor_type="power").count(), 2)

    def test_update_sensor_keeps_its_own_type(self):
        sensor = self.create_sensor(self.device, SensorType.VOLTAGE)
        response = self.client.post(
            reverse("iot:sensor_update", args=[sensor.pk]),
            {"sensor_type": "voltage", "calibration_offset": "1.5", "is_active": ""},
        )
        self.assertEqual(response.status_code, 302)
        sensor.refresh_from_db()
        self.assertEqual(str(sensor.calibration_offset), "1.5000")
        self.assertFalse(sensor.is_active)

    def test_delete_sensor(self):
        sensor = self.create_sensor(self.device)
        response = self.client.post(reverse("iot:sensor_delete", args=[sensor.pk]))
        self.assertRedirects(response, self.device.get_absolute_url())
        self.assertFalse(Sensor.objects.filter(pk=sensor.pk).exists())

    def test_sensor_form_for_missing_device_returns_404(self):
        response = self.client.get(reverse("iot:sensor_create", args=[99999]))
        self.assertEqual(response.status_code, 404)


class IotTranslationTests(IotTestCase):
    def test_list_is_in_tetun_by_default(self):
        response = self.client.get(reverse("iot:list"))
        self.assertEqual(response["Content-Language"], "tet")
        self.assertContains(response, "Perangkat IoT")

    def test_device_type_label_follows_language(self):
        self.create_device("SN-EN", device_type="gateway")
        self.use_language("en")
        response = self.client.get(reverse("iot:list"))
        self.assertContains(response, "Gateway")
