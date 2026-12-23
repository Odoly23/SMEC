import datetime

from crispy_forms.helper import FormHelper
from crispy_forms.layout import Column, Layout, Row
from django import forms
from django.conf import settings
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from locations.models import Location
from main.forms import save_button

from .models import FileFormat, ReportType
from .services import allowed_for


class ReportRequestForm(forms.Form):
    report_type = forms.ChoiceField(choices=ReportType.choices, label=_("Report"))
    file_format = forms.ChoiceField(choices=FileFormat.choices, initial=FileFormat.PDF, label=_("Format"))
    language = forms.ChoiceField(choices=settings.LANGUAGES, label=_("Language"))
    date_from = forms.DateField(label=_("From"), widget=forms.DateInput(attrs={"type": "date"}))
    date_to = forms.DateField(label=_("To"), widget=forms.DateInput(attrs={"type": "date"}))
    location = forms.ModelChoiceField(
        queryset=Location.objects.filter(is_active=True).order_by("name"),
        required=False,
        label=_("Location"),
        empty_label=_("All locations"),
        help_text=_("Used by the energy report."),
    )

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.fields["language"].initial = user.preferred_language or settings.LANGUAGE_CODE
        today = timezone.localdate()
        self.fields["date_from"].initial = today - datetime.timedelta(days=30)
        self.fields["date_to"].initial = today
        self.helper = FormHelper()
        self.helper.form_method = "post"
        self.helper.form_action = reverse("reports:create")
        self.helper.layout = Layout(
            Row(
                Column("report_type", css_class="form-group col-md-4 mb-0"),
                Column("location", css_class="form-group col-md-4 mb-0"),
                Column("file_format", css_class="form-group col-md-2 mb-0"),
                Column("language", css_class="form-group col-md-2 mb-0"),
                css_class="form-row",
            ),
            Row(
                Column("date_from", css_class="form-group col-md-3 mb-0"),
                Column("date_to", css_class="form-group col-md-3 mb-0"),
                css_class="form-row",
            ),
            save_button(_("Make report"), css_class="btn btn-primary"),
        )

    def clean(self):
        cleaned = super().clean()
        report_type = cleaned.get("report_type")
        date_from, date_to = cleaned.get("date_from"), cleaned.get("date_to")
        if report_type and not allowed_for(self.user, report_type):
            raise forms.ValidationError(_("Your role cannot request this report."))
        if date_from and date_to:
            if date_from > date_to:
                self.add_error("date_to", _("The end date must be on or after the start date."))
            elif (date_to - date_from).days > settings.REPORT_MAX_DAYS:
                self.add_error("date_to", _("The period can be at most one year."))
        return cleaned
