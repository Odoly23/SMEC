from django import forms
from django.utils.translation import gettext_lazy as _

from .models import Building, Location


class LocationForm(forms.ModelForm):
    class Meta:
        model = Location
        fields = ["name", "address", "timezone", "is_active"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs["class"] = "form-check-input"
            else:
                field.widget.attrs["class"] = "form-control"
        self.fields["name"].widget.attrs["autofocus"] = True


class BuildingForm(forms.ModelForm):
    class Meta:
        model = Building
        fields = ["name", "code", "is_active"]

    def __init__(self, *args, location, **kwargs):
        # The location is not a form field, so the database uniqueness rule
        # (location, code) is checked here to show a form error, not a 500.
        self.location = location
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs["class"] = "form-check-input"
            else:
                field.widget.attrs["class"] = "form-control"
        self.fields["name"].widget.attrs["autofocus"] = True

    def clean_code(self):
        code = self.cleaned_data["code"].strip()
        duplicates = Building.objects.filter(location=self.location, code__iexact=code)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError(_("A building with this code already exists in this location."))
        return code
