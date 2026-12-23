from django.contrib import admin

from .models import Device, Sensor


class SensorInline(admin.TabularInline):
    model = Sensor
    extra = 0
    readonly_fields = ("unit",)


@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = ("serial_number", "device_type", "machine", "status", "last_seen_at")
    list_filter = ("status", "device_type")
    search_fields = ("serial_number",)
    readonly_fields = ("api_key_hash", "last_seen_at")
    inlines = [SensorInline]
