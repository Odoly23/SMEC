"""Energy used by each machine, calculated from its sensors' readings.

Rules
- Energy sensor (cumulative kWh counter): consumption is the increase of the counter.
  A drop means the meter was reset, so the new value counts as the increase since the reset.
- No energy sensor, but a power sensor (kW): energy is power x time between two readings.
  A gap longer than MAX_GAP is not counted, because the data is missing and the energy is unknown.
- Readings with quality "bad" are ignored.
- Hours are local time (settings.TIME_ZONE). A counter step counts for the hour where it ends;
  a power interval counts for the hour where it starts.
- Days and months are sums of the stored hour rows, so a partial recalculation never overwrites a full period with a partial sum.
"""

import datetime
from collections import defaultdict
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

from iot.models import Sensor, SensorType

from .models import EnergySummary, PeriodType, Quality, Reading

MAX_GAP = datetime.timedelta(minutes=30)
KWH_PLACES = Decimal("0.0001")
SECONDS_PER_HOUR = Decimal(3600)
UTC = datetime.timezone.utc


def local_floor(moment, period):
    """Start of the local hour, day or month that contains moment, as UTC."""
    local = moment.astimezone(timezone.get_current_timezone())
    if period == PeriodType.HOUR:
        local = local.replace(minute=0, second=0, microsecond=0)
    elif period == PeriodType.DAY:
        local = local.replace(hour=0, minute=0, second=0, microsecond=0)
    elif period == PeriodType.MONTH:
        local = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    else:
        raise ValueError(f"Unknown period {period!r}")
    return local.astimezone(UTC)


def next_month_start(moment):
    local = moment.astimezone(timezone.get_current_timezone())
    year, month = (local.year + 1, 1) if local.month == 12 else (local.year, local.month + 1)
    return datetime.datetime(year, month, 1, tzinfo=timezone.get_current_timezone()).astimezone(UTC)


def tariff():
    raw = getattr(settings, "ENERGY_TARIFF_USD_PER_KWH", "")
    if raw in ("", None):
        return None
    try:
        return Decimal(str(raw))
    except InvalidOperation:
        return None


def _sensors(machine, sensor_types):
    return list(Sensor.objects.filter(device__machine=machine, is_active=True, sensor_type__in=sensor_types))


def _usable_readings(sensor, start, end):
    return (
        Reading.objects.filter(sensor=sensor, measured_at__gte=start, measured_at__lt=end)
        .exclude(quality=Quality.BAD)
        .order_by("measured_at")
        .values_list("measured_at", "value")
    )


def _counter_hours(sensor, start, end):
    """Return (kWh per hour, meter reading at the end of each hour) from a cumulative counter."""
    previous = (
        Reading.objects.filter(sensor=sensor, measured_at__lt=start)
        .exclude(quality=Quality.BAD)
        .order_by("-measured_at")
        .values_list("value", flat=True)
        .first()
    )
    kwh = defaultdict(Decimal)
    last = {}
    for measured_at, value in _usable_readings(sensor, start, end).iterator():
        hour = local_floor(measured_at, PeriodType.HOUR)
        if previous is not None:
            # A drop means the meter was reset: the new value is what it counted since the reset.
            kwh[hour] += value - previous if value >= previous else value
        previous = value
        last[hour] = value
    return kwh, last


def _power_hours(sensor, start, end):
    """Return kWh per hour from a power sensor (kW), integrating between readings."""
    rows = list(
        Reading.objects.filter(sensor=sensor, measured_at__gte=start, measured_at__lt=end + MAX_GAP)
        .exclude(quality=Quality.BAD)
        .order_by("measured_at")
        .values_list("measured_at", "value")
    )
    kwh = defaultdict(Decimal)
    for (t1, v1), (t2, _v2) in zip(rows, rows[1:]):
        if t1 >= end:
            break
        gap = t2 - t1
        if gap > MAX_GAP:
            continue
        hours = Decimal(str(gap.total_seconds())) / SECONDS_PER_HOUR
        kwh[local_floor(t1, PeriodType.HOUR)] += v1 * hours
    return kwh


def machine_hours(machine, start, end):
    """Return {hour_start_utc: (kWh, meter_reading_or_None)} for the hours in [start, end).

    If the machine has an energy counter, only counters are used (they are exact). Otherwise power sensors are used.
    """
    result = defaultdict(lambda: [Decimal(0), None])
    counters = _sensors(machine, [SensorType.ENERGY])
    if counters:
        for sensor in counters:
            kwh, last = _counter_hours(sensor, start, end)
            for hour, value in kwh.items():
                result[hour][0] += value
            for hour, value in last.items():
                result[hour][1] = (result[hour][1] or Decimal(0)) + value
    else:
        for sensor in _sensors(machine, [SensorType.POWER]):
            for hour, value in _power_hours(sensor, start, end).items():
                result[hour][0] += value
    return {hour: (values[0], values[1]) for hour, values in result.items()}


def _money(kwh, price):
    if price is None:
        return None
    return (kwh * price).quantize(KWH_PLACES)


def _upsert(rows):
    """Insert rows, or update the existing row for the same machine, period type and start."""
    if not rows:
        return
    target = {"unique_fields": ["machine", "period_type", "period_start"]}
    # MySQL and MariaDB find the conflict by themselves; PostgreSQL needs the fields named.
    if not connection.features.supports_update_conflicts_with_target:
        target = {}
    EnergySummary.objects.bulk_create(
        rows,
        batch_size=500,
        update_conflicts=True,
        update_fields=["energy_kwh", "cumulative_kwh", "cost_usd", "computed_at"],
        **target,
    )


def calculate_machine(machine, start, end):
    """Store hour rows for [start, end) and refresh the day and month rows they belong to.

    Running it again gives the same result. Returns the number of hours that had readings.
    """
    hourly = machine_hours(machine, start, end)
    if not hourly:
        return 0
    price = tariff()
    now = timezone.now()
    with transaction.atomic():
        _upsert([
            EnergySummary(
                machine=machine, period_type=PeriodType.HOUR, period_start=hour,
                energy_kwh=kwh.quantize(KWH_PLACES), cumulative_kwh=meter,
                cost_usd=_money(kwh, price), computed_at=now,
            )
            for hour, (kwh, meter) in hourly.items()
        ])

        # Day and month totals are sums of all stored hours in the affected months.
        window_start = local_floor(min(hourly), PeriodType.MONTH)
        window_end = next_month_start(max(hourly))
        stored = list(
            EnergySummary.objects.filter(
                machine=machine, period_type=PeriodType.HOUR,
                period_start__gte=window_start, period_start__lt=window_end,
            ).order_by("period_start").values_list("period_start", "energy_kwh", "cumulative_kwh")
        )
        for period in (PeriodType.DAY, PeriodType.MONTH):
            totals = defaultdict(lambda: [Decimal(0), None])
            for hour, kwh, meter in stored:
                bucket = totals[local_floor(hour, period)]
                bucket[0] += kwh
                if meter is not None:
                    bucket[1] = meter
            _upsert([
                EnergySummary(
                    machine=machine, period_type=period, period_start=key,
                    energy_kwh=kwh.quantize(KWH_PLACES), cumulative_kwh=meter,
                    cost_usd=_money(kwh, price), computed_at=now,
                )
                for key, (kwh, meter) in totals.items()
            ])
    return len(hourly)
