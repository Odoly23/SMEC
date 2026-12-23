from django.db import models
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
