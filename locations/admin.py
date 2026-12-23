from django.contrib import admin

from .models import Building, Location


class BuildingInline(admin.TabularInline):
    model = Building
    extra = 0


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ("name", "address", "timezone", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "address")
    inlines = [BuildingInline]


@admin.register(Building)
class BuildingAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "location", "is_active")
    list_filter = ("is_active", "location")
    search_fields = ("code", "name")
