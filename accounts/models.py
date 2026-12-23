from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _


class Role(models.TextChoices):
    ADMINISTRATOR = "administrator", _("Administrator")
    MANAGER = "manager", _("Manager")
    TECHNICIAN = "technician", _("Technician")
    OPERATOR = "operator", _("Operator")


class User(AbstractUser):
    """Project user model. Roles and permissions are detailed in Phase 5."""

    role = models.CharField(
        _("role"),
        max_length=20,
        choices=Role.choices,
        default=Role.OPERATOR,
    )
    # Language the user chose. Empty means: follow the language cookie or the default.
    preferred_language = models.CharField(
        _("preferred language"),
        max_length=10,
        blank=True,
        default="",
        help_text=_("Language used across the interface after login."),
    )

    class Meta(AbstractUser.Meta):
        verbose_name = _("user")
        verbose_name_plural = _("users")
