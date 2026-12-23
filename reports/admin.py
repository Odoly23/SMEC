from django.contrib import admin

from .models import ExportJob


@admin.register(ExportJob)
class ExportJobAdmin(admin.ModelAdmin):
    list_display = ("requested_by", "report_type", "file_format", "language", "status", "created_at", "finished_at")
    list_filter = ("report_type", "file_format", "status")
    search_fields = ("requested_by__username",)
    readonly_fields = ("file_path",)
