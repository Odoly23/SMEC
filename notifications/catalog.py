"""Texts for each kind of notification. Keys are stored in the database; text is rendered at display time."""

from django.utils.translation import gettext_lazy as _

TITLES = {
    "machine_fault": _("Machine fault"),
    "machine_maintenance": _("Machine under maintenance"),
    "device_offline": _("Device offline"),
    "energy_anomaly": _("Unusual energy use"),
    "work_order_assigned": _("Work order for you"),
    "work_order_critical": _("Critical work order"),
    "work_order_done": _("Work order done"),
    "control_requested": _("Control request waiting"),
    "control_done": _("Control done in simulation"),
    "control_failed": _("Control not carried out"),
}

MESSAGES = {
    "machine_fault": _("%(machine)s at %(location)s is in fault state."),
    "machine_maintenance": _("%(machine)s at %(location)s is under maintenance."),
    "device_offline": _("Device %(serial)s has not sent data since %(last_seen)s."),
    "energy_anomaly": _("%(machine)s used %(actual)s kWh at %(hour)s. Usually about %(expected)s kWh."),
    "work_order_assigned": _("“%(title)s” on %(machine)s is given to you."),
    "work_order_critical": _("“%(title)s” on %(machine)s has critical priority."),
    "work_order_done": _("“%(title)s” on %(machine)s is done."),
    "control_requested": _("%(user)s asked for “%(command)s” on %(machine)s (device %(device)s). Approve or reject it."),
    "control_done": _("“%(command)s” on %(machine)s was carried out in simulation. The status in SMEC changed."),
    "control_failed": _("“%(command)s” on %(machine)s was not carried out: %(reason)s."),
}
