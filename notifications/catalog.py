"""Texts for each kind of notification. Keys are stored in the database; text is rendered at display time."""

from django.utils.translation import gettext_lazy as _

TITLES = {
    "machine_fault": _("Machine fault"),
    "machine_maintenance": _("Machine under maintenance"),
    "device_offline": _("Device offline"),
}

MESSAGES = {
    "machine_fault": _("%(machine)s at %(location)s is in fault state."),
    "machine_maintenance": _("%(machine)s at %(location)s is under maintenance."),
    "device_offline": _("Device %(serial)s has not sent data since %(last_seen)s."),
}
