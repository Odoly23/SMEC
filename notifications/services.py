from django.conf import settings
from django.utils import timezone, translation

from machines.models import MachineStatus
from users.models import Role, User

from .catalog import MESSAGES, TITLES
from .models import Channel, Notification, NotificationStatus


def recipients_for_admins():
    return User.objects.filter(is_active=True, role__in=[Role.ADMINISTRATOR, Role.MANAGER])


def recipients_for_machine(machine):
    """Responsible technicians plus administrators and managers."""
    technicians = machine.technicians.filter(is_active=True)
    return (technicians | recipients_for_admins()).distinct()


def language_for(user):
    return user.preferred_language or settings.LANGUAGE_CODE


def notify(users, title_key, params=None, url=""):
    """Create one in-app notification per user. The text follows each user's language at display time."""
    now = timezone.now()
    rows = [
        Notification(
            recipient=user,
            channel=Channel.IN_APP,
            title_key=title_key,
            message_params=params or {},
            url=url,
            language=language_for(user),
            status=NotificationStatus.SENT,
            sent_at=now,
        )
        for user in users
    ]
    Notification.objects.bulk_create(rows)
    return len(rows)


def notify_machine_status_change(machine, old_status, new_status):
    if old_status == new_status:
        return 0
    if new_status == MachineStatus.FAULT:
        title_key = "machine_fault"
    elif new_status == MachineStatus.MAINTENANCE:
        title_key = "machine_maintenance"
    else:
        return 0
    params = {"machine": machine.name, "location": machine.location.name}
    return notify(recipients_for_machine(machine), title_key, params, url=machine.get_absolute_url())


def notify_device_offline(device, last_seen_at):
    last_seen = (
        timezone.localtime(last_seen_at).strftime("%Y-%m-%d %H:%M") if last_seen_at else "-"
    )
    params = {"serial": device.serial_number, "last_seen": last_seen}
    return notify(recipients_for_admins(), "device_offline", params, url=device.get_absolute_url())


def render_notification(notification):
    """Return (title, message) in the language the notification was created for."""
    with translation.override(notification.language):
        title = str(TITLES.get(notification.title_key, notification.title_key))
        template = MESSAGES.get(notification.title_key)
        message = str(template) % notification.message_params if template else ""
    return title, message
