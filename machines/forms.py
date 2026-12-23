from django import forms
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _

from locations.models import Building
from users.models import Role

from .models import Machine

User = get_user_model()


class BuildingChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.location.name} · {obj.code} · {obj.name}"


class MachineForm(forms.ModelForm):
    building = BuildingChoiceField(
        queryset=Building.objects.select_related("location").order_by("location__name", "code"),
        label=_("Building"),
    )
    technicians = forms.ModelMultipleChoiceField(
        queryset=User.objects.filter(role=Role.TECHNICIAN, is_active=True).order_by("username"),
        required=False,
        label=_("Responsible technicians"),
        help_text=_("Only users with the technician role are listed."),
    )

    class Meta:
        model = Machine
        fields = ["name", "building", "machine_type", "rated_power_kw", "status", "installed_at", "technicians"]
        widgets = {"installed_at": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs["class"] = "form-check-input"
            else:
                field.widget.attrs["class"] = "form-control"
        self.fields["name"].widget.attrs["autofocus"] = True
