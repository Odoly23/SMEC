from django.contrib import admin

from .models import Notification, NotificationPreference


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("recipient", "title_key", "channel", "status", "attempts", "created_at", "read_at")
    list_filter = ("channel", "status", "title_key")
    search_fields = ("recipient__username",)


@admin.register(NotificationPreference)
class NotificationPreferenceAdmin(admin.ModelAdmin):
    list_display = ("user", "email_enabled", "telegram_enabled")
    search_fields = ("user__username",)
