from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class Command(models.TextChoices):
    START = "start", _("Start")
    STOP = "stop", _("Stop")
    RESET_FAULT = "reset_fault", _("Reset fault")


class RequestStatus(models.TextChoices):
    REQUESTED = "requested", _("Waiting for approval")
    APPROVED = "approved", _("Approved")
    SENT = "sent", _("Sent")
    ACKNOWLEDGED = "acknowledged", _("Done in simulation")
    FAILED = "failed", _("Not carried out")
    REJECTED = "rejected", _("Rejected")


class ResultCode(models.TextChoices):
    OK = "ok", _("Carried out")
    NOT_ALLOWED = "not_allowed", _("Not allowed")
    DISABLED = "disabled", _("Device disabled")
    WRONG_STATE = "wrong_state", _("Wrong machine state")
    REJECTED = "rejected", _("Rejected")


class ControlCommand(models.Model):
    device = models.ForeignKey(
        "iot.Device", on_delete=models.PROTECT, related_name="control_commands", verbose_name=_("device"),
    )
    machine = models.ForeignKey(
        "machines.Machine", on_delete=models.PROTECT, related_name="control_commands", verbose_name=_("machine"),
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="requested_commands",
        verbose_name=_("requested by"),
    )
    command = models.CharField(_("command"), max_length=40, choices=Command.choices)
    reason = models.CharField(_("reason"), max_length=255)
    payload = models.JSONField(_("payload"), default=dict, blank=True)
    status = models.CharField(
        _("status"), max_length=20, choices=RequestStatus.choices, default=RequestStatus.REQUESTED,
    )
    result_code = models.CharField(_("result"), max_length=20, choices=ResultCode.choices, blank=True)
    requested_at = models.DateTimeField(_("requested at"), default=timezone.now)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="decided_commands", verbose_name=_("decided by"),
    )
    decided_at = models.DateTimeField(_("decided at"), null=True, blank=True)
    executed_at = models.DateTimeField(_("executed at"), null=True, blank=True)

    class Meta:
        ordering = ["-requested_at", "-id"]
        verbose_name = _("control command")
        verbose_name_plural = _("control commands")

    def __str__(self):
        return f"{self.get_command_display()} · {self.device} · {self.get_status_display()}"

    @property
    def is_pending(self):
        return self.status == RequestStatus.REQUESTED
