from django import forms
from django.utils.translation import gettext_lazy as _

from machines.models import Machine

from .models import Device, Sensor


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
        fields = ["serial_number", "device_type", "protocol", "machine", "status"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"
        self.fields["serial_number"].widget.attrs["autofocus"] = True


class SensorForm(forms.ModelForm):
    class Meta:
        model = Sensor
        fields = ["sensor_type", "calibration_offset", "is_active"]

    def __init__(self, *args, device, **kwargs):
        # The device is not a form field, so the (device, sensor_type) rule is
        # checked here to show a form error instead of a server error.
        self.device = device
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs["class"] = "form-check-input"
            else:
                field.widget.attrs["class"] = "form-control"

    def clean_sensor_type(self):
        sensor_type = self.cleaned_data["sensor_type"]
        duplicates = Sensor.objects.filter(device=self.device, sensor_type=sensor_type)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError(_("This device already has a sensor of this type."))
        return sensor_type
