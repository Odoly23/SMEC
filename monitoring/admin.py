from django.contrib import admin

from .models import Reading


@admin.register(Reading)
class ReadingAdmin(admin.ModelAdmin):
    list_display = ("sensor", "measured_at", "value", "quality")
    list_filter = ("quality", "sensor__sensor_type")
    date_hierarchy = "measured_at"
    # Readings come from devices through the API, so the admin only reads them.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
