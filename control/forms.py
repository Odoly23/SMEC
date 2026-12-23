from crispy_forms.helper import FormHelper
from crispy_forms.layout import Column, Layout, Row
from django import forms
from django.urls import reverse
from django.utils.translation import gettext, gettext_lazy as _

from iot.models import Device
from main.forms import save_button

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
        # The request is sent from the control page, so the form posts to the request URL.
        self.helper = FormHelper()
        self.helper.form_method = "post"
        self.helper.form_action = reverse("control:request")
        self.helper.layout = Layout(
            Row(
                Column("device", css_class="form-group col-md-6 mb-0"),
                Column("command", css_class="form-group col-md-6 mb-0"),
                css_class="form-row",
            ),
            Row(
                Column("reason", css_class="form-group col-md-12 mb-0"),
                css_class="form-row",
            ),
            save_button(_("Send for approval"), css_class="btn btn-primary"),
        )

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
