import datetime
import json
import struct
from decimal import Decimal
from io import StringIO
from types import SimpleNamespace
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from iot.forms import SensorForm
from iot.models import Device, DeviceStatus, Protocol, RegisterType, Sensor
from notifications.models import Notification
from users.models import Role

from .modbus import ModbusReadError, decode_registers, poll_device, read_sensor
from .models import Reading
from .mqtt import MqttMessageError, handle_message, serial_from_topic

User = get_user_model()


def make_device(serial, protocol=Protocol.HTTP, status=DeviceStatus.ONLINE, **extra):
    device = Device(serial_number=serial, protocol=protocol, status=status, **extra)
    device.issue_api_key()
    device.save()
    return device


def reading_body(sensor_type="voltage", value="220.0"):
    measured = timezone.now() - datetime.timedelta(minutes=1)
    return {"readings": [{
        "sensor_type": sensor_type,
        "measured_at": measured.astimezone(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
        "value": value,
    }]}


class DecodeTests(SimpleTestCase):
    def test_uint16_and_int16(self):
        self.assertEqual(decode_registers(RegisterType.UINT16, [65535]), 65535)
        self.assertEqual(decode_registers(RegisterType.INT16, [65535]), -1)
        self.assertEqual(decode_registers(RegisterType.INT16, [0x7FFF]), 32767)

    def test_float32_big_endian_two_registers(self):
        high, low = struct.unpack(">HH", struct.pack(">f", 220.5))
        self.assertEqual(decode_registers(RegisterType.FLOAT32, [high, low]), 220.5)

    def test_unknown_type_is_rejected(self):
        with self.assertRaises(ValueError):
            decode_registers("bcd", [1])


class FakeResult:
    def __init__(self, registers=None, error=False):
        self.registers = registers or []
        self._error = error

    def isError(self):
        return self._error


class FakeModbusClient:
    """Stands in for pymodbus. registers maps a register address to its raw value."""

    def __init__(self, registers, connected=True):
        self.registers = registers
        self.connected = connected
        self.closed = False

    def connect(self):
        return self.connected

    def read_holding_registers(self, address, count=1, device_id=1):
        if address not in self.registers:
            return FakeResult(error=True)
        return FakeResult(registers=self.registers[address][:count])

    def close(self):
        self.closed = True


class ModbusPollTests(TestCase):
    def setUp(self):
        # close_old_connections() is for long-running processes; inside a test transaction it would drop the test's connection.
        patcher = mock.patch("monitoring.management.commands.modbus_poll.close_old_connections")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.device = make_device("PM-1", Protocol.MODBUS_TCP, host="192.0.2.10", port=502, unit_id=3)
        self.voltage = Sensor.objects.create(
            device=self.device, sensor_type="voltage", register_address=100,
            data_type=RegisterType.UINT16, scale=Decimal("0.1"), calibration_offset=Decimal("1.0"),
        )
        self.power = Sensor.objects.create(
            device=self.device, sensor_type="power", register_address=200,
            data_type=RegisterType.FLOAT32, scale=Decimal("1"),
        )

    def test_poll_stores_scaled_values_with_offset(self):
        high, low = struct.unpack(">HH", struct.pack(">f", 12.5))
        client = FakeModbusClient({100: [2205], 200: [high, low]})
        result = poll_device(self.device, client=client)
        self.assertEqual(result["accepted"], 2)
        voltage = Reading.objects.get(sensor=self.voltage)
        self.assertEqual(voltage.value, Decimal("221.5000"))  # 2205 * 0.1 + 1.0
        self.assertEqual(Reading.objects.get(sensor=self.power).value, Decimal("12.5000"))
        self.device.refresh_from_db()
        self.assertEqual(self.device.status, DeviceStatus.ONLINE)

    def test_one_failing_register_does_not_stop_the_others(self):
        client = FakeModbusClient({100: [2200]})  # register 200 is missing: error response
        result = poll_device(self.device, client=client)
        self.assertEqual(result["accepted"], 1)
        self.assertEqual(len(result["errors"]), 1)
        self.assertIn("power", result["errors"][0])

    def test_unreachable_device_raises(self):
        with self.assertRaisesMessage(ModbusReadError, "cannot connect"):
            poll_device(self.device, client=FakeModbusClient({}, connected=False))
        self.assertFalse(Reading.objects.exists())

    def test_nothing_readable_raises(self):
        with self.assertRaises(ModbusReadError):
            poll_device(self.device, client=FakeModbusClient({}))

    def test_own_client_is_closed(self):
        with mock.patch("monitoring.modbus.ModbusTcpClient") as factory:
            factory.return_value = FakeModbusClient({100: [1], 200: [0, 0]})
            poll_device(self.device)
        factory.assert_called_once_with("192.0.2.10", port=502, timeout=3)
        self.assertTrue(factory.return_value.closed)

    def test_read_sensor_applies_scale(self):
        client = FakeModbusClient({100: [3000]})
        self.assertEqual(read_sensor(client, self.device, self.voltage), Decimal("300.0000"))

    @mock.patch("monitoring.management.commands.modbus_poll.time.sleep")
    def test_command_marks_unreachable_device_offline_and_notifies_once(self, sleep):
        User.objects.create_user(username="admin1", password="x-test-only-pass-123", role=Role.ADMINISTRATOR)
        with mock.patch("monitoring.management.commands.modbus_poll.poll_device",
                        side_effect=ModbusReadError("cannot connect")):
            call_command("modbus_poll", "--max-cycles", "2", stdout=StringIO(), stderr=StringIO())
        self.device.refresh_from_db()
        self.assertEqual(self.device.status, DeviceStatus.OFFLINE)
        self.assertEqual(Notification.objects.filter(title_key="device_offline").count(), 1)

    def test_disabled_modbus_device_is_not_polled(self):
        self.device.status = DeviceStatus.DISABLED
        self.device.save()
        with mock.patch("monitoring.management.commands.modbus_poll.poll_device") as poll:
            call_command("modbus_poll", "--max-cycles", "1", stdout=StringIO(), stderr=StringIO())
        poll.assert_not_called()


class ModbusValidationTests(TestCase):
    def test_modbus_device_needs_host(self):
        device = Device(serial_number="PM-2", protocol=Protocol.MODBUS_TCP, host="")
        device.issue_api_key()
        with self.assertRaises(Exception) as ctx:
            device.full_clean()
        self.assertIn("host", ctx.exception.message_dict)

    def test_sensor_form_requires_register_for_modbus_device(self):
        device = make_device("PM-3", Protocol.MODBUS_TCP, host="192.0.2.11")
        form = SensorForm(
            data={"sensor_type": "voltage", "calibration_offset": "0", "is_active": "on",
                  "register_address": "", "data_type": "uint16", "scale": "1"},
            device=device,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("register_address", form.errors)

    def test_http_sensor_needs_no_register(self):
        device = make_device("EM-9")
        form = SensorForm(
            data={"sensor_type": "voltage", "calibration_offset": "0", "is_active": "on",
                  "register_address": "", "data_type": "uint16", "scale": "1"},
            device=device,
        )
        self.assertTrue(form.is_valid(), form.errors)


class MqttTopicTests(SimpleTestCase):
    def test_serial_from_topic(self):
        self.assertEqual(serial_from_topic("smec/EM-1/readings"), "EM-1")

    def test_bad_topics_are_rejected(self):
        for topic in ["smec/readings", "other/EM-1/readings", "smec/EM-1/status", "smec//readings", "smec/a/b/readings"]:
            with self.subTest(topic=topic), self.assertRaises(MqttMessageError):
                serial_from_topic(topic)


class MqttMessageTests(TestCase):
    def setUp(self):
        self.device = make_device("MQ-1", Protocol.MQTT)
        Sensor.objects.create(device=self.device, sensor_type="voltage")

    def test_message_stores_readings_and_marks_online(self):
        self.device.status = DeviceStatus.OFFLINE
        self.device.save()
        result = handle_message("smec/MQ-1/readings", json.dumps(reading_body()).encode())
        self.assertEqual(result["accepted"], 1)
        self.assertEqual(Reading.objects.count(), 1)
        self.device.refresh_from_db()
        self.assertEqual(self.device.status, DeviceStatus.ONLINE)

    def test_unknown_or_wrong_protocol_device_is_refused(self):
        make_device("EM-7")  # HTTP device
        for topic in ["smec/NOPE/readings", "smec/EM-7/readings"]:
            with self.subTest(topic=topic), self.assertRaisesMessage(MqttMessageError, "No MQTT device"):
                handle_message(topic, json.dumps(reading_body()).encode())

    def test_disabled_device_is_refused(self):
        self.device.status = DeviceStatus.DISABLED
        self.device.save()
        with self.assertRaisesMessage(MqttMessageError, "disabled"):
            handle_message("smec/MQ-1/readings", json.dumps(reading_body()).encode())

    def test_bad_payloads_are_refused(self):
        for payload in [b"not json", b'{"readings": []}', b'{"other": 1}', b"[1,2]"]:
            with self.subTest(payload=payload), self.assertRaises(MqttMessageError):
                handle_message("smec/MQ-1/readings", payload)

    def test_partial_batch_is_stored_and_bad_item_reported(self):
        good = reading_body()["readings"][0]
        body = {"readings": [good, {"sensor_type": "voltage", "measured_at": "not-a-time", "value": "2"}]}
        result = handle_message("smec/MQ-1/readings", json.dumps(body).encode())
        self.assertEqual(result["accepted"], 1)
        self.assertEqual(len(result["rejected"]), 1)

    def test_mqtt_command_refuses_to_start_without_broker(self):
        with self.assertRaises(CommandError):
            call_command("mqtt_ingest", "--host", "127.0.0.1", "--port", "1", stdout=StringIO())
