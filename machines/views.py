from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils.translation import gettext as _
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from locations.models import Location
from notifications.services import notify_machine_status_change

from users.mixins import MANAGE_ROLES, RoleRequiredMixin
from .forms import MachineForm
from .models import Machine, MachineStatus


class MachineListView(LoginRequiredMixin, ListView):
    model = Machine
    template_name = "machines/machine_list.html"
    context_object_name = "machines"
    paginate_by = 20

    def get_queryset(self):
        queryset = Machine.objects.select_related("building__location")
        self.query = self.request.GET.get("q", "").strip()
        self.status = self.request.GET.get("status", "")
        self.location_id = self.request.GET.get("location", "")
        if self.query:
            queryset = queryset.filter(Q(name__icontains=self.query))
        if self.status in MachineStatus.values:
            queryset = queryset.filter(status=self.status)
        if self.location_id.isdigit():
            queryset = queryset.filter(building__location_id=self.location_id)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            title=_("Machines"),
            query=self.query,
            status=self.status,
            location_id=self.location_id,
            statuses=MachineStatus.choices,
            locations=Location.objects.all(),
            filtered=bool(self.query or self.status or self.location_id),
        )
        return context


class MachineDetailView(LoginRequiredMixin, DetailView):
    model = Machine
    template_name = "machines/machine_detail.html"

    def get_queryset(self):
        return Machine.objects.select_related("building__location").prefetch_related("technicians")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = self.object.name
        return context


class MachineCreateView(RoleRequiredMixin, SuccessMessageMixin, CreateView):
    allowed_roles = MANAGE_ROLES
    model = Machine
    form_class = MachineForm
    template_name = "machines/machine_form.html"
    success_message = _("Machine created successfully.")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = _("New machine")
        return context


class MachineUpdateView(RoleRequiredMixin, SuccessMessageMixin, UpdateView):
    allowed_roles = MANAGE_ROLES
    model = Machine
    form_class = MachineForm
    template_name = "machines/machine_form.html"
    success_message = _("Machine updated successfully.")

    def form_valid(self, form):
        # form.initial still holds the status from the database, before this edit.
        old_status = form.initial.get("status")
        response = super().form_valid(form)
        notify_machine_status_change(self.object, old_status, self.object.status)
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = _("Edit machine")
        return context


class MachineDeleteView(RoleRequiredMixin, DeleteView):
    allowed_roles = MANAGE_ROLES
    model = Machine
    template_name = "machines/machine_confirm_delete.html"
    success_url = reverse_lazy("machines:list")

    def form_valid(self, form):
        name = self.object.name
        try:
            response = super().form_valid(form)
        except ProtectedError:
            messages.error(self.request, _("This machine cannot be deleted because other records still use it."))
            return redirect(self.object.get_absolute_url())
        messages.success(self.request, _("Machine “%(name)s” was deleted.") % {"name": name})
        return response
