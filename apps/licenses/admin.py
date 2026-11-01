from django.contrib import admin

from .models import LicenseWatch


@admin.register(LicenseWatch)
class LicenseWatchAdmin(admin.ModelAdmin):
    list_display = ("user", "license_number", "is_active", "notified_at", "created_at")
    list_filter = ("is_active",)
    search_fields = ("user__email", "license_number")
    autocomplete_fields = ("user",)
