from django.contrib import admin

from .models import WalletItem


@admin.register(WalletItem)
class WalletItemAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "category", "expiry_date", "is_pinned")
    list_filter = ("category", "is_pinned")
    search_fields = ("title", "user__email")
    exclude = ("reference_number", "qr_payload", "notes", "file")

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
