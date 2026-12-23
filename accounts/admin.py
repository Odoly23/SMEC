from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    fieldsets = BaseUserAdmin.fieldsets + (
        ("SMEC", {"fields": ("role", "preferred_language")}),
    )
    list_display = ("username", "email", "role", "preferred_language", "is_staff")
    list_filter = ("role", "is_staff", "is_superuser", "is_active")
