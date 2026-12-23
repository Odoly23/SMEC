from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class Priority(models.TextChoices):
    LOW = "low", _("Low")
    MEDIUM = "medium", _("Medium")
    HIGH = "high", _("High")
    CRITICAL = "critical", _("Critical")


class OrderStatus(models.TextChoices):
    OPEN = "open", _("Open")
    IN_PROGRESS = "in_progress", _("In progress")
    DONE = "done", _("Done")
    CANCELLED = "cancelled", _("Cancelled")


# Where an order may go next. Done is final; a cancelled order can be opened again.
TRANSITIONS = {
    OrderStatus.OPEN: {OrderStatus.IN_PROGRESS, OrderStatus.CANCELLED},
    OrderStatus.IN_PROGRESS: {OrderStatus.DONE, OrderStatus.CANCELLED, OrderStatus.OPEN},
    OrderStatus.DONE: set(),
    OrderStatus.CANCELLED: {OrderStatus.OPEN},
}
ACTIVE_STATUSES = [OrderStatus.OPEN, OrderStatus.IN_PROGRESS]


class WorkOrder(models.Model):
    machine = models.ForeignKey(
        "machines.Machine", on_delete=models.PROTECT, related_name="work_orders", verbose_name=_("machine"),
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_work_orders",
        verbose_name=_("assigned to"),
        help_text=_("A technician."),
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_work_orders",
        verbose_name=_("created by"),
    )
    title = models.CharField(_("title"), max_length=150)
    description = models.TextField(_("description"), blank=True)
    priority = models.CharField(_("priority"), max_length=10, choices=Priority.choices, default=Priority.MEDIUM)
    status = models.CharField(_("status"), max_length=20, choices=OrderStatus.choices, default=OrderStatus.OPEN)
    scheduled_at = models.DateTimeField(_("scheduled for"), null=True, blank=True)
    completed_at = models.DateTimeField(_("completed at"), null=True, blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = _("work order")
        verbose_name_plural = _("work orders")

    def __str__(self):
        return f"{self.title} · {self.machine}"

    def get_absolute_url(self):
        return reverse("maintenance:detail", args=[self.pk])

    def can_move_to(self, new_status):
        return new_status in TRANSITIONS.get(self.status, set())

    @property
    def is_overdue(self):
        return bool(self.scheduled_at and self.scheduled_at < timezone.now() and self.status in ACTIVE_STATUSES)
