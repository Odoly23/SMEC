from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Count, Q
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils.translation import gettext as _
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from users.mixins import MANAGE_ROLES, RoleRequiredMixin
from .forms import BuildingForm, LocationForm
from .models import Building, Location


class LocationListView(LoginRequiredMixin, ListView):
    model = Location
    template_name = "locations/location_list.html"
    context_object_name = "locations"
    paginate_by = 20

    def get_queryset(self):
        queryset = Location.objects.annotate(building_count=Count("buildings"))
        self.query = self.request.GET.get("q", "").strip()
        if self.query:
            queryset = queryset.filter(
                Q(name__icontains=self.query) | Q(address__icontains=self.query)
            )
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = _("Locations")
        context["query"] = self.query
        return context


class LocationDetailView(LoginRequiredMixin, DetailView):
    model = Location
    template_name = "locations/location_detail.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = self.object.name
        context["buildings"] = self.object.buildings.all()
        return context


class LocationCreateView(RoleRequiredMixin, SuccessMessageMixin, CreateView):
    allowed_roles = MANAGE_ROLES
    model = Location
    form_class = LocationForm
    template_name = "locations/location_form.html"
    success_message = _("Location created successfully.")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = _("New location")
        return context


class LocationUpdateView(RoleRequiredMixin, SuccessMessageMixin, UpdateView):
    allowed_roles = MANAGE_ROLES
    model = Location
    form_class = LocationForm
    template_name = "locations/location_form.html"
    success_message = _("Location updated successfully.")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = _("Edit location")
        return context


class LocationDeleteView(RoleRequiredMixin, DeleteView):
    allowed_roles = MANAGE_ROLES
    model = Location
    template_name = "locations/location_confirm_delete.html"
    success_url = reverse_lazy("locations:list")

    def form_valid(self, form):
        name = self.object.name
        try:
            response = super().form_valid(form)
        except ProtectedError:
            messages.error(
                self.request,
                _("This location cannot be deleted because it still has buildings."),
            )
            return redirect(self.object.get_absolute_url())
        messages.success(self.request, _("Location “%(name)s” was deleted.") % {"name": name})
        return response


class BuildingCreateView(RoleRequiredMixin, SuccessMessageMixin, CreateView):
    allowed_roles = MANAGE_ROLES
    model = Building
    form_class = BuildingForm
    template_name = "locations/building_form.html"
    success_message = _("Building created successfully.")

    def dispatch(self, request, *args, **kwargs):
        self.location = get_object_or_404(Location, pk=kwargs["location_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["location"] = self.location
        return kwargs

    def form_valid(self, form):
        form.instance.location = self.location
        return super().form_valid(form)

    def get_success_url(self):
        return self.location.get_absolute_url()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = _("New building")
        context["location"] = self.location
        return context


class BuildingUpdateView(RoleRequiredMixin, SuccessMessageMixin, UpdateView):
    allowed_roles = MANAGE_ROLES
    model = Building
    form_class = BuildingForm
    template_name = "locations/building_form.html"
    success_message = _("Building updated successfully.")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["location"] = self.get_object().location
        return kwargs

    def get_success_url(self):
        return self.object.location.get_absolute_url()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = _("Edit building")
        context["location"] = self.object.location
        return context


class BuildingDeleteView(RoleRequiredMixin, DeleteView):
    allowed_roles = MANAGE_ROLES
    model = Building
    template_name = "locations/building_confirm_delete.html"

    def get_success_url(self):
        return self.object.location.get_absolute_url()

    def form_valid(self, form):
        label = str(self.object)
        location = self.object.location
        try:
            super().form_valid(form)
        except ProtectedError:
            messages.error(
                self.request,
                _("This building cannot be deleted because other records still use it."),
            )
            return redirect(location.get_absolute_url())
        messages.success(self.request, _("Building “%(name)s” was deleted.") % {"name": label})
        return redirect(location.get_absolute_url())

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = _("Delete building")
        context["location"] = self.object.location
        return context
