"""Modbus TCP: SMEC asks the device for its holding registers on a timer.

Each sensor of a Modbus device has a register address, a data type and a scale.
Word order is big-endian, the common default for energy meters. Check the device manual
if values look like garbage (for example, a float that is really two swapped words).
"""

import struct
from decimal import Decimal

from django.utils import timezone
from pymodbus.client import ModbusTcpClient
from pymodbus.exceptions import ModbusException

from iot.models import RegisterType

from .ingest import ingest_readings

DEFAULT_PORT = 502
TIMEOUT_SECONDS = 3
QUANTUM = Decimal("0.0001")  # matches the DECIMAL(16,4) column


class ModbusReadError(Exception):
    """The device could not be read. The poller marks it offline."""


def register_count(data_type):
    return 2 if data_type == RegisterType.FLOAT32 else 1


def decode_registers(data_type, registers):
    if data_type == RegisterType.UINT16:
        return registers[0]
    if data_type == RegisterType.INT16:
        return struct.unpack(">h", struct.pack(">H", registers[0]))[0]
    if data_type == RegisterType.FLOAT32:
        return struct.unpack(">f", struct.pack(">HH", registers[0], registers[1]))[0]
    raise ValueError(f"Unknown data type {data_type!r}")


def read_sensor(client, device, sensor):
    result = client.read_holding_registers(
        sensor.register_address, count=register_count(sensor.data_type), device_id=device.unit_id
    )
    if result.isError():
        raise ModbusReadError(f"register {sensor.register_address} returned an error")
    raw = decode_registers(sensor.data_type, result.registers)
    return (Decimal(str(raw)) * sensor.scale).quantize(QUANTUM)


def poll_device(device, client=None):
    """Read every active Modbus sensor of one device and store the values.

    Returns the ingest result. Raises ModbusReadError when the device cannot be reached
    or when no sensor could be read. Some sensors failing alone is reported in "errors".
    """
    own_client = client is None
    client = client or ModbusTcpClient(device.host, port=device.port or DEFAULT_PORT, timeout=TIMEOUT_SECONDS)
    now = timezone.now().replace(microsecond=0)
    items, errors = [], []
    try:
        if not client.connect():
            raise ModbusReadError(f"cannot connect to {device.host}")
        for sensor in device.sensors.filter(is_active=True, register_address__isnull=False):
            try:
                value = read_sensor(client, device, sensor)
            except (ModbusReadError, ModbusException, OSError) as exc:
                errors.append(f"{sensor.sensor_type}: {exc}")
                continue
            items.append({
                "sensor_type": sensor.sensor_type,
                "measured_at": now.isoformat().replace("+00:00", "Z"),
                "value": str(value),
                "quality": "good",
            })
    except (ModbusException, OSError) as exc:
        raise ModbusReadError(f"{device.host}: {exc}") from exc
    finally:
        if own_client:
            client.close()

    if not items:
        raise ModbusReadError("; ".join(errors) or f"no active sensors with a register address on {device.serial_number}")
    result = ingest_readings(device, items)
    result["errors"] = errors
    return result
