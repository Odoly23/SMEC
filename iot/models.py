import hashlib
import hmac
import secrets

from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from machines.models import Machine


def _hash_key(key):
    # Device keys are random 256-bit values, so a fast hash is enough here.
    # A leaked hash does not reveal the key.
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


class DeviceType(models.TextChoices):
    ENERGY_METER = "energy_meter", _("Energy meter")
    GATEWAY = "gateway", _("Gateway")
    SIMULATOR = "simulator", _("Simulator")
    OTHER = "other", _("Other")


class Protocol(models.TextChoices):
    HTTP = "http", _("HTTP with device key")
    MQTT = "mqtt", _("MQTT (topic smec/<serial>/readings)")
    MODBUS_TCP = "modbus_tcp", _("Modbus TCP (polled by SMEC)")


class RegisterType(models.TextChoices):
    UINT16 = "uint16", _("Unsigned 16-bit (1 register)")
    INT16 = "int16", _("Signed 16-bit (1 register)")
    FLOAT32 = "float32", _("32-bit float (2 registers, big-endian)")


class DeviceStatus(models.TextChoices):
    ONLINE = "online", _("Online")
    OFFLINE = "offline", _("Offline")
    DISABLED = "disabled", _("Disabled")


class SensorType(models.TextChoices):
    VOLTAGE = "voltage", _("Voltage")
    CURRENT = "current", _("Current")
    POWER = "power", _("Active power")
    ENERGY = "energy", _("Energy")
    TEMPERATURE = "temperature", _("Temperature")
    FREQUENCY = "frequency", _("Frequency")
    POWER_FACTOR = "power_factor", _("Power factor")


SENSOR_UNITS = {
    SensorType.VOLTAGE: "V",
    SensorType.CURRENT: "A",
    SensorType.POWER: "kW",
    SensorType.ENERGY: "kWh",
    SensorType.TEMPERATURE: "°C",
    SensorType.FREQUENCY: "Hz",
    SensorType.POWER_FACTOR: "",
}


class Device(models.Model):
    serial_number = models.CharField(_("serial number"), max_length=100, unique=True)
    device_type = models.CharField(
        _("device type"), max_length=40, choices=DeviceType.choices, default=DeviceType.ENERGY_METER
    )
    protocol = models.CharField(
        _("protocol"), max_length=20, choices=Protocol.choices, default=Protocol.HTTP
    )
    # Blank is allowed: a device can be registered before it is installed.
    # SET_NULL: deleting a machine keeps the device, which becomes unassigned.
    machine = models.ForeignKey(
        Machine,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="devices",
        verbose_name=_("machine"),
    )
    status = models.CharField(
        _("status"), max_length=20, choices=DeviceStatus.choices, default=DeviceStatus.OFFLINE
    )
    last_seen_at = models.DateTimeField(_("last seen"), null=True, blank=True)
    # Network address, used by Modbus TCP devices that SMEC polls.
    host = models.CharField(
        _("host"), max_length=255, blank=True, help_text=_("IP address or host name (Modbus TCP only).")
    )
    port = models.PositiveIntegerField(
        _("port"), null=True, blank=True, help_text=_("Leave empty for the Modbus default, 502.")
    )
    unit_id = models.PositiveSmallIntegerField(
        _("unit ID"), default=1, help_text=_("Modbus slave address of the device.")
    )
    # Only the hash of the device key is stored. The key itself is shown once.
    # Only administrators can change this. When on, approved control commands may change the machine
    # in simulation (Phase 18). Off by default: no device is controllable until an administrator allows it.
    control_allowed = models.BooleanField(
        _("control allowed"), default=False,
        help_text=_("Administrators only. Approved commands may then change this machine's status in SMEC."),
    )
    api_key_hash = models.CharField(max_length=128, blank=True, default="", editable=False)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["serial_number"]
        verbose_name = _("device")
        verbose_name_plural = _("devices")

    def __str__(self):
        return self.serial_number

    def get_absolute_url(self):
        return reverse("iot:detail", args=[self.pk])

    @property
    def has_api_key(self):
        return bool(self.api_key_hash)

    def clean(self):
        super().clean()
        if self.protocol == Protocol.MODBUS_TCP and not self.host:
            raise ValidationError({"host": _("A Modbus TCP device needs an IP address or host name.")})

    def issue_api_key(self):
        """Create a new key, store its hash and return the plain key once.

        The previous key stops working immediately.
        """
        key = secrets.token_urlsafe(32)
        self.api_key_hash = _hash_key(key)
        return key

    def check_api_key(self, key):
        if not self.api_key_hash or not key:
            return False
        return hmac.compare_digest(self.api_key_hash, _hash_key(key))

    def authenticate(self, key):
        """Used by the reading endpoint (Phase 11): valid key and not disabled."""
        return self.status != DeviceStatus.DISABLED and self.check_api_key(key)


class Sensor(models.Model):
    # PROTECT: deleting a device must not delete sensors that readings refer to later.
    device = models.ForeignKey(
        Device,
        on_delete=models.PROTECT,
        related_name="sensors",
        verbose_name=_("device"),
    )
    sensor_type = models.CharField(_("sensor type"), max_length=40, choices=SensorType.choices)
    unit = models.CharField(_("unit"), max_length=20, blank=True, editable=False)
    calibration_offset = models.DecimalField(
        _("calibration offset"),
        max_digits=12,
        decimal_places=4,
        default=0,
        help_text=_("Added to every reading from this sensor."),
    )
    is_active = models.BooleanField(_("active"), default=True)
    # Modbus TCP only: where the value is in the device's holding registers.
    register_address = models.PositiveIntegerField(
        _("register address"), null=True, blank=True, help_text=_("Holding register number (Modbus TCP only).")
    )
    data_type = models.CharField(
        _("data type"), max_length=10, choices=RegisterType.choices, default=RegisterType.UINT16
    )
    scale = models.DecimalField(
        _("scale"),
        max_digits=12,
        decimal_places=6,
        default=1,
        help_text=_("The raw register value is multiplied by this before the offset is added."),
    )

    class Meta:
        ordering = ["sensor_type"]
        verbose_name = _("sensor")
        verbose_name_plural = _("sensors")
        constraints = [
            models.UniqueConstraint(
                fields=["device", "sensor_type"],
                name="uniq_sensor_type_per_device",
                violation_error_message=_("This device already has a sensor of this type."),
            ),
        ]

    def __str__(self):
        return f"{self.get_sensor_type_display()} ({self.device})"

    def clean(self):
        super().clean()
        if self.device_id and self.device.protocol == Protocol.MODBUS_TCP and self.register_address is None:
            raise ValidationError({"register_address": _("Give the register address for this Modbus device.")})

    def save(self, *args, **kwargs):
        # The unit always follows the sensor type, so it cannot drift.
        self.unit = SENSOR_UNITS.get(self.sensor_type, "")
        super().save(*args, **kwargs)
