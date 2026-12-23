"""Makes believable readings for a single-phase energy meter.

The output is deterministic when a seed is given, so tests and demos repeat.
Profiles:
  normal - typical day: low at night, higher in the afternoon.
  peak   - same day, heavier load (higher power, current and temperature).
  fault  - like normal, plus a voltage and frequency dip from 10:00 to 11:00
           local time, with suspect and bad quality readings.
"""

import datetime
import math
import random

from django.utils import timezone

from iot.models import SensorType

PROFILES = ("normal", "peak", "fault")
SUPPORTED_TYPES = set(SensorType.values)
FAULT_HOUR = 10  # local hour when the fault profile dips


def daily_load(local_hour):
    """0.1 at night, about 1.0 in the afternoon."""
    return 0.55 + 0.45 * math.sin(2 * math.pi * (local_hour - 8) / 24)


def floor_to_step(moment, step_minutes):
    step = step_minutes * 60
    seconds = int(moment.timestamp()) // step * step
    return datetime.datetime.fromtimestamp(seconds, tz=datetime.timezone.utc)


def generate_readings(sensor_types, start, end, step_minutes=5, profile="normal", seed=None, state=None):
    """Return a list of readings from start to end (inclusive), one row per sensor per step.

    state keeps the energy counter between calls (live mode), so it never goes back.
    """
    if profile not in PROFILES:
        raise ValueError(f"Unknown profile: {profile}")
    types = [t for t in sensor_types if t in SUPPORTED_TYPES]
    if not types:
        return []

    rng = random.Random(seed)
    state = state if state is not None else {}
    state.setdefault("energy", 1000.0)
    tz = timezone.get_current_timezone()
    step = datetime.timedelta(minutes=step_minutes)
    step_hours = step_minutes / 60
    peak = 1.4 if profile == "peak" else 1.0

    readings = []
    moment = floor_to_step(start, step_minutes)
    while moment <= end:
        local = moment.astimezone(tz)
        load = daily_load(local.hour + local.minute / 60)
        in_fault = profile == "fault" and local.hour == FAULT_HOUR

        voltage = 220.0 + rng.gauss(0, 1.0) - (25.0 if in_fault else 0.0)
        power = (5.0 + 20.0 * load) * peak * rng.uniform(0.97, 1.03)
        power_factor = min(1.0, max(0.6, 0.92 - 0.08 * load + rng.gauss(0, 0.01)))
        current = power * 1000.0 / (voltage * power_factor)
        frequency = 50.0 + rng.gauss(0, 0.02) - (0.3 if in_fault else 0.0)
        temperature = 26.0 + 6.0 * load + (5.0 if peak > 1 else 0.0) + rng.gauss(0, 0.3)
        state["energy"] += power * step_hours

        if in_fault:
            quality = "bad" if rng.random() < 0.3 else "suspect"
        else:
            quality = "suspect" if rng.random() < 0.01 else "good"

        values = {
            SensorType.VOLTAGE: voltage,
            SensorType.CURRENT: current,
            SensorType.POWER: power,
            SensorType.ENERGY: state["energy"],
            SensorType.TEMPERATURE: temperature,
            SensorType.FREQUENCY: frequency,
            SensorType.POWER_FACTOR: power_factor,
        }
        for sensor_type in types:
            readings.append({
                "sensor_type": sensor_type,
                "measured_at": moment,
                "value": round(values[sensor_type], 4),
                "quality": quality,
            })
        moment += step
    return readings
