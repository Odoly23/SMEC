from django.contrib import admin

from .models import WorkOrder


@admin.register(WorkOrder)
class WorkOrderAdmin(admin.ModelAdmin):
    list_display = ("title", "machine", "priority", "status", "assigned_to", "scheduled_at")
    list_filter = ("status", "priority")
    search_fields = ("title", "machine__name")
