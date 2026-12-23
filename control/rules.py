"""The only commands SMEC accepts, and what each one does.

Important: this is a simulation. An approved command changes the machine status stored in SMEC.
Nothing is sent to the equipment. Real control needs a separate, reviewed design.
"""

from django.utils.translation import gettext_lazy as _

from iot.models import DeviceStatus
from machines.models import MachineStatus

from .models import Command, ResultCode

# command -> (machine states it may start from, state it produces)
COMMAND_RULES = {
    Command.START: ({MachineStatus.IDLE, MachineStatus.STOPPED}, MachineStatus.RUNNING),
    Command.STOP: ({MachineStatus.RUNNING, MachineStatus.IDLE}, MachineStatus.STOPPED),
    Command.RESET_FAULT: ({MachineStatus.FAULT}, MachineStatus.IDLE),
}

RESULT_TEXT = {
    ResultCode.OK: _("carried out in simulation"),
    ResultCode.NOT_ALLOWED: _("not allowed for this equipment"),
    ResultCode.DISABLED: _("the device is disabled"),
    ResultCode.WRONG_STATE: _("the machine is not in a state where this command applies"),
    ResultCode.REJECTED: _("rejected by an approver"),
}


def check(device, command):
    """Return None when the command may be requested or run now, or a ResultCode explaining why not."""
    if device.machine_id is None or not device.control_allowed:
        return ResultCode.NOT_ALLOWED
    if device.status == DeviceStatus.DISABLED:
        return ResultCode.DISABLED
    allowed_from, _target = COMMAND_RULES[command]
    if device.machine.status not in allowed_from:
        return ResultCode.WRONG_STATE
    return None
