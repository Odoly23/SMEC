from decimal import Decimal

from django import forms
from django.utils.translation import gettext_lazy as _

from machines.models import Machine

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
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"
        self.fields["serial_number"].widget.attrs["autofocus"] = True
        # Optional in the form: an empty value falls back to the model default, as in clean_unit_id.
        self.fields["unit_id"].required = False
        # Only administrators may allow simulated control; everyone else cannot see or change the flag.
        if not can_control:
            del self.fields["control_allowed"]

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
        for name, field in self.fields.items():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs["class"] = "form-check-input"
            else:
                field.widget.attrs["class"] = "form-control"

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
