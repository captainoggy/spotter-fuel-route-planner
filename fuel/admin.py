from django.contrib import admin

from fuel.models import FuelPriceRecord, FuelStation, StationGeocodeTask


@admin.register(FuelPriceRecord)
class FuelPriceRecordAdmin(admin.ModelAdmin):
    list_display = ("opis_truckstop_id", "truckstop_name", "city", "state", "retail_price", "source_file")
    search_fields = ("truckstop_name", "address", "city", "state")
    list_filter = ("state", "source_file")


@admin.register(FuelStation)
class FuelStationAdmin(admin.ModelAdmin):
    list_display = ("opis_truckstop_id", "display_name", "city", "state", "retail_price", "geocode_status")
    search_fields = ("display_name", "address", "city", "state")
    list_filter = ("state", "geocode_status")


@admin.register(StationGeocodeTask)
class StationGeocodeTaskAdmin(admin.ModelAdmin):
    list_display = ("station", "status", "attempts", "created_at", "finished_at")
    list_filter = ("status",)


# Register your models here.
