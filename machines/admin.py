from django.contrib import admin

from .models import Machine


@admin.register(Machine)
class MachineAdmin(admin.ModelAdmin):
    list_display = ("name", "building", "machine_type", "rated_power_kw", "status")
    list_filter = ("status", "machine_type", "building__location")
    search_fields = ("name",)
    filter_horizontal = ("technicians",)
