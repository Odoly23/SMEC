from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from locations.models import Building
from users.models import Role


class MachineType(models.TextChoices):
    GENERATOR = "generator", _("Generator")
    PUMP = "pump", _("Pump")
    COMPRESSOR = "compressor", _("Compressor")
    HVAC = "hvac", _("Air conditioning / HVAC")
    MOTOR = "motor", _("Motor")
    LIGHTING = "lighting", _("Lighting")
    OTHER = "other", _("Other")


class MachineStatus(models.TextChoices):
    RUNNING = "running", _("Running")
    IDLE = "idle", _("Idle")
    STOPPED = "stopped", _("Stopped")
    MAINTENANCE = "maintenance", _("Under maintenance")
    FAULT = "fault", _("Fault")


class Machine(models.Model):
    # PROTECT: deleting a building must not silently delete its machines.
    building = models.ForeignKey(
        Building,
        on_delete=models.PROTECT,
        related_name="machines",
        verbose_name=_("building"),
    )
    name = models.CharField(_("name"), max_length=150)
    machine_type = models.CharField(
        _("machine type"),
        max_length=60,
        choices=MachineType.choices,
        default=MachineType.OTHER,
    )
    rated_power_kw = models.DecimalField(
        _("rated power (kW)"),
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
        help_text=_("Installed power of the machine."),
    )
    status = models.CharField(
        _("status"),
        max_length=20,
        choices=MachineStatus.choices,
        default=MachineStatus.STOPPED,
        help_text=_("Set manually for now. Live status comes from IoT devices later."),
    )
    installed_at = models.DateField(_("installed on"), null=True, blank=True)
    technicians = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="machines",
        limit_choices_to={"role": Role.TECHNICIAN},
        verbose_name=_("responsible technicians"),
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("machine")
        verbose_name_plural = _("machines")
        constraints = [
            models.UniqueConstraint(
                fields=["building", "name"],
                name="uniq_machine_name_per_building",
                violation_error_message=_("A machine with this name already exists in this building."),
            ),
        ]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("machines:detail", args=[self.pk])

    @property
    def location(self):
        return self.building.location
