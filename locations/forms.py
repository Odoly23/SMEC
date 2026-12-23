from crispy_forms.helper import FormHelper
from crispy_forms.layout import Column, Layout, Row
from django import forms
from django.utils.translation import gettext_lazy as _

from main.forms import save_button

from .models import Building, Location


class LocationForm(forms.ModelForm):
    class Meta:
        model = Location
        fields = ["name", "address", "timezone", "is_active"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["name"].widget.attrs["autofocus"] = True
        self.helper = FormHelper()
        self.helper.form_method = "post"
        self.helper.layout = Layout(
            Row(
                Column("name", css_class="form-group col-md-8 mb-0"),
                Column("timezone", css_class="form-group col-md-4 mb-0"),
                css_class="form-row",
            ),
            Row(
                Column("address", css_class="form-group col-md-12 mb-0"),
                css_class="form-row",
            ),
            Row(
                Column("is_active", css_class="form-group col-md-12 mb-0"),
                css_class="form-row",
            ),
            save_button(),
        )


class BuildingForm(forms.ModelForm):
    class Meta:
        model = Building
        fields = ["name", "code", "is_active"]

    def __init__(self, *args, location, **kwargs):
        # The location is not a form field, so the database uniqueness rule
        # (location, code) is checked here to show a form error, not a 500.
        self.location = location
        super().__init__(*args, **kwargs)
        self.fields["name"].widget.attrs["autofocus"] = True
        self.helper = FormHelper()
        self.helper.form_method = "post"
        self.helper.layout = Layout(
            Row(
                Column("name", css_class="form-group col-md-8 mb-0"),
                Column("code", css_class="form-group col-md-4 mb-0"),
                css_class="form-row",
            ),
            Row(
                Column("is_active", css_class="form-group col-md-12 mb-0"),
                css_class="form-row",
            ),
            save_button(),
        )

    def clean_code(self):
        code = self.cleaned_data["code"].strip()
        duplicates = Building.objects.filter(location=self.location, code__iexact=code)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError(_("A building with this code already exists in this location."))
        return code
