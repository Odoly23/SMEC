from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _


def validate_timezone(value):
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValidationError(_("Enter a valid time zone, for example Asia/Dili."))


class Location(models.Model):
    name = models.CharField(_("name"), max_length=150)
    address = models.CharField(_("address"), max_length=255, blank=True)
    timezone = models.CharField(
        _("time zone"),
        max_length=64,
        default="Asia/Dili",
        validators=[validate_timezone],
    )
    is_active = models.BooleanField(_("active"), default=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("location")
        verbose_name_plural = _("locations")

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("locations:detail", args=[self.pk])


class Building(models.Model):
    location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,  # a location with buildings cannot be deleted
        related_name="buildings",
        verbose_name=_("location"),
    )
    name = models.CharField(_("name"), max_length=150)
    code = models.CharField(_("code"), max_length=40)
    is_active = models.BooleanField(_("active"), default=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["code"]
        verbose_name = _("building")
        verbose_name_plural = _("buildings")
        constraints = [
            models.UniqueConstraint(
                fields=["location", "code"],
                name="uniq_building_code_per_location",
            ),
        ]

    def __str__(self):
        return f"{self.code} · {self.name}"
