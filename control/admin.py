from django.contrib import admin

from .models import ControlCommand


@admin.register(ControlCommand)
class ControlCommandAdmin(admin.ModelAdmin):
    list_display = ("device", "machine", "command", "status", "result_code", "requested_by", "decided_by", "requested_at")
    list_filter = ("status", "command", "result_code")
    search_fields = ("device__serial_number", "machine__name")
    readonly_fields = ("device", "machine", "command", "requested_by", "reason", "requested_at", "decided_by", "decided_at", "executed_at")
