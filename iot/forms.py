from decimal import Decimal

from crispy_forms.helper import FormHelper
from crispy_forms.layout import Column, HTML, Layout, Row
from django import forms
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from machines.models import Machine
from main.forms import form_footer

from .models import Device, RegisterType, Sensor


class MachineChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.location.name} · {obj.building.code} · {obj.name}"


class DeviceForm(forms.ModelForm):
    machine = MachineChoiceField(
        queryset=Machine.objects.select_related("building__location").order_by("building__location__name", "name"),
        required=False,
        label=_("Machine"),
        empty_label=_("Not installed yet"),
    )

    class Meta:
        model = Device
        fields = [
            "serial_number", "device_type", "protocol", "host", "port", "unit_id", "machine", "status",
            "control_allowed",
        ]

    def __init__(self, *args, can_control=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["serial_number"].widget.attrs["autofocus"] = True
        # Optional in the form: an empty value falls back to the model default, as in clean_unit_id.
        self.fields["unit_id"].required = False
        # Only administrators may allow simulated control; everyone else cannot see or change the flag.
        if not can_control:
            del self.fields["control_allowed"]

        last_row = [Column("machine", css_class="form-group col-md-6 mb-0"), Column("status", css_class="form-group col-md-3 mb-0")]
        if can_control:
            last_row.append(Column("control_allowed", css_class="form-group col-md-3 mb-0"))
        rows = [
            Row(
                Column("serial_number", css_class="form-group col-md-6 mb-0"),
                Column("device_type", css_class="form-group col-md-3 mb-0"),
                Column("protocol", css_class="form-group col-md-3 mb-0"),
                css_class="form-row",
            ),
            Row(
                Column("host", css_class="form-group col-md-6 mb-0"),
                Column("port", css_class="form-group col-md-3 mb-0"),
                Column("unit_id", css_class="form-group col-md-3 mb-0"),
                css_class="form-row",
            ),
            Row(*last_row, css_class="form-row"),
        ]
        if self.instance.pk is None:
            # The key is shown once, after saving. Tell the user before they save.
            rows.append(HTML(format_html('<p class="text-muted small">{}</p>',
                                         _("A device key is created when you save. It is shown only once."))))
        self.helper = FormHelper()
        self.helper.form_method = "post"
        self.helper.layout = Layout(*rows, form_footer())

    def clean_unit_id(self):
        return self.cleaned_data.get("unit_id") or 1


class SensorForm(forms.ModelForm):
    class Meta:
        model = Sensor
        fields = ["sensor_type", "calibration_offset", "is_active", "register_address", "data_type", "scale"]

    def __init__(self, *args, device, **kwargs):
        # The device is not a form field, so the (device, sensor_type) rule is
        # checked here to show a form error instead of a server error.
        # The model's clean() also needs the device to check Modbus register fields.
        self.device = device
        super().__init__(*args, **kwargs)
        self.instance.device = device
        # Optional in the form: an empty value falls back to the model default (see clean_data_type, clean_scale).
        self.fields["data_type"].required = False
        self.fields["scale"].required = False
        self.helper = FormHelper()
        self.helper.form_method = "post"
        self.helper.layout = Layout(
            Row(
                Column("sensor_type", css_class="form-group col-md-4 mb-0"),
                Column("calibration_offset", css_class="form-group col-md-4 mb-0"),
                Column("is_active", css_class="form-group col-md-4 mb-0"),
                css_class="form-row",
            ),
            Row(
                Column("register_address", css_class="form-group col-md-4 mb-0"),
                Column("data_type", css_class="form-group col-md-4 mb-0"),
                Column("scale", css_class="form-group col-md-4 mb-0"),
                css_class="form-row",
            ),
            form_footer(),
        )

    def clean_data_type(self):
        return self.cleaned_data.get("data_type") or RegisterType.UINT16

    def clean_scale(self):
        scale = self.cleaned_data.get("scale")
        return scale if scale is not None else Decimal("1")

    def clean_sensor_type(self):
        sensor_type = self.cleaned_data["sensor_type"]
        duplicates = Sensor.objects.filter(device=self.device, sensor_type=sensor_type)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError(_("This device already has a sensor of this type."))
        return sensor_type
