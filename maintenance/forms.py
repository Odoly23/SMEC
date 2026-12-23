from crispy_forms.helper import FormHelper
from crispy_forms.layout import Column, Layout, Row
from django import forms
from django.utils.translation import gettext_lazy as _

from machines.models import Machine
from main.forms import save_button
from users.models import Role, User

from .models import WorkOrder


class WorkOrderForm(forms.ModelForm):
    class Meta:
        model = WorkOrder
        fields = ["machine", "title", "description", "priority", "assigned_to", "scheduled_at"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "scheduled_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
        }
        labels = {"assigned_to": _("Technician")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["machine"].queryset = Machine.objects.select_related("building__location").order_by("name")
        self.fields["assigned_to"].queryset = User.objects.filter(role=Role.TECHNICIAN, is_active=True).order_by("username")
        self.fields["assigned_to"].required = False
        self.fields["scheduled_at"].input_formats = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"]
        self.helper = FormHelper()
        self.helper.form_method = "post"
        self.helper.layout = Layout(
            Row(
                Column("title", css_class="form-group col-md-8 mb-0"),
                Column("priority", css_class="form-group col-md-4 mb-0"),
                css_class="form-row",
            ),
            Row(
                Column("machine", css_class="form-group col-md-6 mb-0"),
                Column("assigned_to", css_class="form-group col-md-6 mb-0"),
                css_class="form-row",
            ),
            Row(
                Column("scheduled_at", css_class="form-group col-md-6 mb-0"),
                css_class="form-row",
            ),
            Row(
                Column("description", css_class="form-group col-md-12 mb-0"),
                css_class="form-row",
            ),
            save_button(),
        )
