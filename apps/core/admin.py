from django.contrib import admin

from .models import ExchangeRate, MetalRate


@admin.register(ExchangeRate)
class ExchangeRateAdmin(admin.ModelAdmin):
    list_display = ("iso3", "name", "unit", "buy", "sell", "rate_date", "fetched_at")
    list_filter = ("rate_date",)
    search_fields = ("iso3", "name")
    ordering = ("-rate_date", "iso3")
    date_hierarchy = "rate_date"


@admin.register(MetalRate)
class MetalRateAdmin(admin.ModelAdmin):
    list_display = ("metal", "grade", "unit", "price", "prev_price", "rate_date", "fetched_at")
    list_filter = ("metal", "grade", "unit", "rate_date")
    ordering = ("-rate_date", "metal", "unit")
    date_hierarchy = "rate_date"
