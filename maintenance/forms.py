from django import forms
from django.utils.translation import gettext_lazy as _

from machines.models import Machine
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
