from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("recipient", "title_key", "channel", "status", "created_at", "read_at")
    list_filter = ("channel", "status", "title_key")
    search_fields = ("recipient__username",)
