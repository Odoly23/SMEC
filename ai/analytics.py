"""Anomaly detection and consumption forecast, with simple, explainable statistics.

Method (model version "seasonal-median-4w-v1")
- For an hour, the expected energy is the median of the same local hour in the previous 4 weeks.
  A week back is exactly 168 hours, so weekday and hour of day line up (Asia/Dili has no daylight saving).
- The spread is the median absolute deviation (MAD) of those same weeks, scaled to match a standard deviation,
  with a floor so a very steady machine does not produce huge scores.
- An hour is unusual when the robust z-score is at least 3.5 and the difference is at least 1 kWh.
- A forecast is the expected value for each future hour, from past weeks only.

Why no ML library yet: the data is one energy total per machine per hour, and this method is easy to explain and check.
It needs no extra packages. A better model can replace baseline() later and keep the same tables.
"""

import datetime
from decimal import Decimal
from statistics import median

from django.db import connection, transaction
from django.utils import timezone

from machines.models import Machine
from monitoring.energy import local_floor
from monitoring.models import EnergySummary, PeriodType

from .models import Anomaly, Forecast

MODEL_VERSION = "seasonal-median-4w-v1"
WEEK = datetime.timedelta(days=7)
HOUR = datetime.timedelta(hours=1)
WEEKS_BACK = 4
MIN_SAMPLES = 3
Z_THRESHOLD = Decimal("3.5")
MIN_DEVIATION_KWH = Decimal("1.0")
MAD_TO_SD = Decimal("1.4826")
SCALE_FLOOR_KWH = Decimal("0.5")
SCALE_FLOOR_SHARE = Decimal("0.05")
PLACES = Decimal("0.0001")


def hourly_values(machine, start, end):
    """{hour_start_utc: kWh} from the stored hourly energy totals in [start, end)."""
    return dict(
        EnergySummary.objects.filter(
            machine=machine, period_type=PeriodType.HOUR, period_start__gte=start, period_start__lt=end,
        ).values_list("period_start", "energy_kwh")
    )


def weekly_samples(values, target):
    samples = []
    for weeks_back in range(1, WEEKS_BACK + 1):
        key = target - weeks_back * WEEK
        if key in values:
            samples.append(values[key])
    return samples


def baseline(samples):
    """Return (expected, scale) from past samples, or None when there are too few."""
    if len(samples) < MIN_SAMPLES:
        return None
    expected = Decimal(median(samples))
    deviation = Decimal(median(abs(x - expected) for x in samples))
    scale = max(
        MAD_TO_SD * deviation,
        expected * SCALE_FLOOR_SHARE,
        SCALE_FLOOR_KWH,
    )
    return expected, scale


def predict_hour(values, target):
    """Expected kWh for one hour, using only earlier weeks. None when there is not enough history."""
    result = baseline(weekly_samples(values, target))
    return None if result is None else result[0]


def detect_anomalies(machine, start, end):
    """Return unsaved Anomaly objects for the completed hours in [start, end)."""
    values = hourly_values(machine, start - WEEKS_BACK * WEEK, end)
    found = []
    for hour in sorted(h for h in values if h >= start):
        result = baseline(weekly_samples(values, hour))
        if result is None:
            continue
        expected, scale = result
        actual = values[hour]
        deviation = actual - expected
        score = (deviation / scale).quantize(PLACES)
        if abs(score) < Z_THRESHOLD or abs(deviation) < MIN_DEVIATION_KWH:
            continue
        reason = "energy_above_normal" if deviation > 0 else "energy_below_normal"
        found.append(Anomaly(
            machine=machine, detected_at=hour, score=score, reason_key=reason,
            actual_kwh=actual.quantize(PLACES), expected_kwh=expected.quantize(PLACES),
        ))
    return found


def forecast_hours(machine, start, hours):
    """Return unsaved Forecast objects for the next `hours` hours from start (hours must be at most 168)."""
    values = hourly_values(machine, start - WEEKS_BACK * WEEK, start)
    created = timezone.now()
    rows = []
    for index in range(hours):
        target = start + index * HOUR
        expected = predict_hour(values, target)
        if expected is None:
            continue
        rows.append(Forecast(
            machine=machine, target_start=target, target_end=target + HOUR,
            predicted_kwh=max(expected, Decimal(0)).quantize(PLACES),
            model_version=MODEL_VERSION, created_at=created,
        ))
    return rows


def backtest_mape(machine, start, end):
    """Mean absolute percentage error of the method over past hours in [start, end). None if no hour could be tested."""
    values = hourly_values(machine, start - WEEKS_BACK * WEEK, end)
    errors = []
    for hour in sorted(h for h in values if h >= start):
        actual = values[hour]
        expected = predict_hour(values, hour)
        if expected is None or actual <= 0:
            continue
        errors.append(abs(expected - actual) / actual)
    if not errors:
        return None
    return (sum(errors) / len(errors) * 100).quantize(Decimal("0.1"))


def upsert_forecasts(rows):
    if not rows:
        return
    target = {"unique_fields": ["machine", "target_start", "model_version"]}
    if not connection.features.supports_update_conflicts_with_target:
        target = {}
    Forecast.objects.bulk_create(
        rows, batch_size=500, update_conflicts=True,
        update_fields=["predicted_kwh", "target_end", "created_at"], **target,
    )


def save_new_anomalies(candidates):
    """Save anomalies that are not already stored. Return the ones that are new, so only they are announced."""
    new = []
    with transaction.atomic():
        for item in candidates:
            _, created = Anomaly.objects.get_or_create(
                machine=item.machine, detected_at=item.detected_at, reason_key=item.reason_key,
                defaults={
                    "score": item.score, "actual_kwh": item.actual_kwh,
                    "expected_kwh": item.expected_kwh,
                },
            )
            if created:
                new.append(item)
    return new


def machines_with_energy():
    return Machine.objects.filter(energy_summaries__period_type=PeriodType.HOUR).distinct()


def current_hour_start():
    """Start of the hour that is still running. Earlier hours are complete."""
    return local_floor(timezone.now(), PeriodType.HOUR)
