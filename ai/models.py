from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class AnomalyStatus(models.TextChoices):
    OPEN = "open", _("Open")
    ACKNOWLEDGED = "acknowledged", _("Acknowledged")
    RESOLVED = "resolved", _("Resolved")
    FALSE_POSITIVE = "false_positive", _("False alarm")


class Anomaly(models.Model):
    """An unusual value. Energy anomalies have a machine and no sensor; the sensor field is for later sensor checks."""

    sensor = models.ForeignKey(
        "iot.Sensor", on_delete=models.SET_NULL, null=True, blank=True, related_name="anomalies",
        verbose_name=_("sensor"),
    )
    machine = models.ForeignKey(
        "machines.Machine", on_delete=models.SET_NULL, null=True, blank=True, related_name="anomalies",
        verbose_name=_("machine"),
    )
    # The hour that was unusual (UTC start), not the time the job ran.
    detected_at = models.DateTimeField(_("hour"))
    score = models.DecimalField(_("score"), max_digits=8, decimal_places=4, help_text=_("Robust z-score."))
    reason_key = models.CharField(_("reason"), max_length=80)
    status = models.CharField(
        _("status"), max_length=20, choices=AnomalyStatus.choices, default=AnomalyStatus.OPEN
    )
    # Added to the schema: the numbers behind the score, so a person can judge it.
    actual_kwh = models.DecimalField(_("measured (kWh)"), max_digits=14, decimal_places=4, null=True, blank=True)
    expected_kwh = models.DecimalField(_("expected (kWh)"), max_digits=14, decimal_places=4, null=True, blank=True)
    created_at = models.DateTimeField(_("created at"), default=timezone.now)

    class Meta:
        ordering = ["-detected_at", "machine__name"]
        verbose_name = _("anomaly")
        verbose_name_plural = _("anomalies")
        constraints = [
            models.UniqueConstraint(fields=["machine", "detected_at", "reason_key"], name="uniq_anomaly_per_hour"),
        ]

    def __str__(self):
        return f"{self.machine or self.sensor} · {self.detected_at:%Y-%m-%d %H:%M} · {self.reason_key}"


class Forecast(models.Model):
    machine = models.ForeignKey(
        "machines.Machine", on_delete=models.CASCADE, related_name="forecasts", verbose_name=_("machine"),
    )
    target_start = models.DateTimeField(_("hour"), help_text=_("Start of the forecast hour, UTC."))
    target_end = models.DateTimeField(_("hour end"))
    predicted_kwh = models.DecimalField(_("predicted (kWh)"), max_digits=14, decimal_places=4)
    model_version = models.CharField(_("model version"), max_length=40)
    created_at = models.DateTimeField(_("created at"), default=timezone.now)

    class Meta:
        ordering = ["machine__name", "target_start"]
        verbose_name = _("forecast")
        verbose_name_plural = _("forecasts")
        constraints = [
            models.UniqueConstraint(
                fields=["machine", "target_start", "model_version"], name="uniq_forecast_per_hour",
            ),
        ]

    def __str__(self):
        return f"{self.machine} · {self.target_start:%Y-%m-%d %H:%M} · {self.predicted_kwh} kWh"
