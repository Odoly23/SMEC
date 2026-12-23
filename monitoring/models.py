from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from iot.models import Sensor


class Quality(models.TextChoices):
    GOOD = "good", _("Good")
    SUSPECT = "suspect", _("Suspect")
    BAD = "bad", _("Bad")


class Reading(models.Model):
    # PROTECT: a sensor with readings cannot be deleted silently.
    sensor = models.ForeignKey(
        Sensor,
        on_delete=models.PROTECT,
        related_name="readings",
        verbose_name=_("sensor"),
    )
    # Time measured on the device, stored in UTC.
    measured_at = models.DateTimeField(_("measured at"))
    received_at = models.DateTimeField(_("received at"), auto_now_add=True)
    # Value after the sensor's calibration offset was added.
    value = models.DecimalField(_("value"), max_digits=16, decimal_places=4)
    quality = models.CharField(
        _("quality"), max_length=10, choices=Quality.choices, default=Quality.GOOD
    )

    class Meta:
        ordering = ["-measured_at"]
        verbose_name = _("reading")
        verbose_name_plural = _("readings")
        # The same sensor and time twice is a retry from the device: keep one.
        # This unique index also serves queries by sensor and time.
        constraints = [
            models.UniqueConstraint(
                fields=["sensor", "measured_at"],
                name="uniq_reading_sensor_time",
            ),
        ]

    def __str__(self):
        return f"{self.sensor} {self.value} @ {self.measured_at:%Y-%m-%d %H:%M}"


class PeriodType(models.TextChoices):
    HOUR = "hour", _("Hour")
    DAY = "day", _("Day")
    MONTH = "month", _("Month")


class EnergySummary(models.Model):
    """Energy used by one machine in one period. Hours are calculated from readings; days and months add up hours."""

    machine = models.ForeignKey(
        "machines.Machine",
        on_delete=models.CASCADE,
        related_name="energy_summaries",
        verbose_name=_("machine"),
    )
    period_type = models.CharField(_("period"), max_length=10, choices=PeriodType.choices)
    period_start = models.DateTimeField(_("period start"), help_text=_("Start of the period, UTC."))
    energy_kwh = models.DecimalField(_("energy (kWh)"), max_digits=14, decimal_places=4, default=0)
    # Meter counter at the end of the period. Empty when the machine has no energy counter.
    cumulative_kwh = models.DecimalField(
        _("meter reading (kWh)"), max_digits=16, decimal_places=4, null=True, blank=True
    )
    cost_usd = models.DecimalField(_("cost (USD)"), max_digits=14, decimal_places=4, null=True, blank=True)
    computed_at = models.DateTimeField(_("calculated at"), default=timezone.now)

    class Meta:
        ordering = ["-period_start", "machine__name"]
        verbose_name = _("energy summary")
        verbose_name_plural = _("energy summaries")
        constraints = [
            models.UniqueConstraint(
                fields=["machine", "period_type", "period_start"],
                name="uniq_energy_period",
            ),
        ]

    def __str__(self):
        return f"{self.machine} · {self.period_type} · {self.period_start:%Y-%m-%d %H:%M}"
