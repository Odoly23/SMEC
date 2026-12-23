from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from users.decorators import allowed_users
from users.mixins import MANAGE_ROLES, RoleRequiredMixin
from users.models import Role

from .forms import DeviceForm, SensorForm
from .models import Device, DeviceStatus, Sensor


def render_api_key(request, device, key):
    """Show a new device key once. It is never stored in plain text or in messages."""
    response = render(request, "iot/device_api_key.html", {"device": device, "key": key, "title": device.serial_number})
    response["Cache-Control"] = "no-store"
    return response


class DeviceListView(LoginRequiredMixin, ListView):
    model = Device
    template_name = "iot/device_list.html"
    context_object_name = "devices"
    paginate_by = 20

    def get_queryset(self):
        queryset = Device.objects.select_related("machine__building__location")
        self.query = self.request.GET.get("q", "").strip()
        self.status = self.request.GET.get("status", "")
        if self.query:
            queryset = queryset.filter(Q(serial_number__icontains=self.query))
        if self.status in DeviceStatus.values:
            queryset = queryset.filter(status=self.status)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            title=_("IoT devices"),
            query=self.query,
            status=self.status,
            statuses=DeviceStatus.choices,
            filtered=bool(self.query or self.status),
        )
        return context


class DeviceDetailView(LoginRequiredMixin, DetailView):
    model = Device
    template_name = "iot/device_detail.html"

    def get_queryset(self):
        return Device.objects.select_related("machine__building__location").prefetch_related("sensors")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = self.object.serial_number
        return context


class DeviceFormControlMixin:
    """Pass can_control to DeviceForm: only administrators see the control-allowed switch."""

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["can_control"] = self.request.user.role == Role.ADMINISTRATOR
        return kwargs


class DeviceCreateView(RoleRequiredMixin, DeviceFormControlMixin, CreateView):
    allowed_roles = MANAGE_ROLES
    model = Device
    form_class = DeviceForm
    template_name = "iot/device_form.html"

    def form_valid(self, form):
        device = form.save(commit=False)
        key = device.issue_api_key()
        device.save()
        self.object = device
        return render_api_key(self.request, device, key)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = _("New device")
        return context


class DeviceUpdateView(RoleRequiredMixin, DeviceFormControlMixin, SuccessMessageMixin, UpdateView):
    allowed_roles = MANAGE_ROLES
    model = Device
    form_class = DeviceForm
    template_name = "iot/device_form.html"
    success_message = _("Device updated successfully.")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = _("Edit device")
        return context


class DeviceDeleteView(RoleRequiredMixin, DeleteView):
    allowed_roles = MANAGE_ROLES
    model = Device
    template_name = "iot/device_confirm_delete.html"
    success_url = reverse_lazy("iot:list")

    def form_valid(self, form):
        serial = self.object.serial_number
        try:
            response = super().form_valid(form)
        except ProtectedError:
            messages.error(self.request, _("This device cannot be deleted because it still has sensors."))
            return redirect(self.object.get_absolute_url())
        messages.success(self.request, _("Device “%(name)s” was deleted.") % {"name": serial})
        return response


@login_required
@require_POST
@allowed_users(allowed_roles=MANAGE_ROLES)
def device_regenerate_key(request, pk):
    device = get_object_or_404(Device, pk=pk)
    key = device.issue_api_key()
    device.save(update_fields=["api_key_hash", "updated_at"])
    return render_api_key(request, device, key)


class SensorBaseMixin:
    """Resolves the parent device after the login check has run."""

    def get_device(self):
        if not hasattr(self, "_device"):
            self._device = get_object_or_404(Device, pk=self.kwargs["device_pk"])
        return self._device

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["device"] = self.get_device()
        return kwargs

    def get_success_url(self):
        return self.get_device().get_absolute_url()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["device"] = self.get_device()
        return context


class SensorCreateView(RoleRequiredMixin, SensorBaseMixin, SuccessMessageMixin, CreateView):
    allowed_roles = MANAGE_ROLES
    model = Sensor
    form_class = SensorForm
    template_name = "iot/sensor_form.html"
    success_message = _("Sensor created successfully.")

    def form_valid(self, form):
        form.instance.device = self.get_device()
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = _("New sensor")
        return context


class SensorUpdateView(RoleRequiredMixin, SensorBaseMixin, SuccessMessageMixin, UpdateView):
    allowed_roles = MANAGE_ROLES
    model = Sensor
    form_class = SensorForm
    template_name = "iot/sensor_form.html"
    success_message = _("Sensor updated successfully.")

    def get_device(self):
        return self.get_object().device

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = _("Edit sensor")
        return context


class SensorDeleteView(RoleRequiredMixin, DeleteView):
    allowed_roles = MANAGE_ROLES
    model = Sensor
    template_name = "iot/sensor_confirm_delete.html"

    def get_success_url(self):
        return self.object.device.get_absolute_url()

    def form_valid(self, form):
        label = str(self.object)
        device = self.object.device
        try:
            super().form_valid(form)
        except ProtectedError:
            messages.error(self.request, _("This sensor cannot be deleted because other records still use it."))
            return redirect(device.get_absolute_url())
        messages.success(self.request, _("Sensor “%(name)s” was deleted.") % {"name": label})
        return redirect(device.get_absolute_url())

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["device"] = self.object.device
        context["title"] = _("Delete sensor")
        return context
