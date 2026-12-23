from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext

from notifications.services import notify, recipients_for_admins

from .models import ControlCommand, RequestStatus, ResultCode
from .rules import COMMAND_RULES, RESULT_TEXT, check


def _approvers_except(user):
    return [u for u in recipients_for_admins() if u.pk != user.pk]


def announce_request(command):
    notify(
        _approvers_except(command.requested_by),
        "control_requested",
        {
            "user": command.requested_by.username,
            "command": command.command,
            "machine": command.machine.name,
            "device": command.device.serial_number,
        },
        url=reverse("control:list"),
    )


def _announce_outcome(command):
    params = {"command": command.command, "machine": command.machine.name}
    if command.status == RequestStatus.ACKNOWLEDGED:
        key = "control_done"
    else:
        key = "control_failed"
        # The reason is written in the language of the person who decided. Kept short on purpose.
        params["reason"] = str(RESULT_TEXT[command.result_code])
    notify([command.requested_by], key, params, url=reverse("control:list"))


@transaction.atomic
def approve(command_id, approver):
    """Approve, then run the command in simulation. The status change and the record are one transaction."""
    command = ControlCommand.objects.select_for_update().select_related(
        "device__machine", "machine", "requested_by",
    ).get(pk=command_id)
    if command.requested_by_id == approver.pk:
        raise PermissionDenied  # the requester never decides their own request
    now = timezone.now()
    command.decided_by = approver
    command.decided_at = now
    command.status = RequestStatus.APPROVED
    # Check again: the machine or the device may have changed since the request.
    code = check(command.device, command.command)
    if code is None:
        machine = command.device.machine
        _allowed_from, target = COMMAND_RULES[command.command]
        command.status = RequestStatus.SENT
        machine.status = target
        machine.save(update_fields=["status", "updated_at"])
        command.status = RequestStatus.ACKNOWLEDGED
        command.result_code = ResultCode.OK
    else:
        command.status = RequestStatus.FAILED
        command.result_code = code
    command.executed_at = now
    command.save()
    _announce_outcome(command)
    return command


@transaction.atomic
def reject(command_id, approver):
    command = ControlCommand.objects.select_for_update().select_related("machine", "requested_by").get(pk=command_id)
    if command.requested_by_id == approver.pk:
        raise PermissionDenied
    command.status = RequestStatus.REJECTED
    command.result_code = ResultCode.REJECTED
    command.decided_by = approver
    command.decided_at = timezone.now()
    command.save()
    _announce_outcome(command)
    return command
