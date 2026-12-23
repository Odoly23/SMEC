from django import forms
from django.utils.translation import gettext, gettext_lazy as _

from iot.models import Device

from .models import Command
from .rules import RESULT_TEXT, check


class ControlRequestForm(forms.Form):
    device = forms.ModelChoiceField(
        queryset=Device.objects.filter(control_allowed=True, machine__isnull=False)
        .select_related("machine")
        .order_by("serial_number"),
        label=_("Device"),
        empty_label=None,
    )
    command = forms.ChoiceField(choices=Command.choices, label=_("Command"))
    reason = forms.CharField(max_length=255, label=_("Reason"), help_text=_("Why this command is needed."))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"

    def clean(self):
        cleaned = super().clean()
        device = cleaned.get("device")
        command = cleaned.get("command")
        if device and command:
            code = check(device, command)
            if code is not None:
                raise forms.ValidationError(
                    gettext("This command cannot be requested now: %(reason)s.") % {"reason": RESULT_TEXT[code]}
                )
        return cleaned
