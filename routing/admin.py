from django.contrib import admin

from routing.models import GeocodeCache, RouteCache


@admin.register(GeocodeCache)
class GeocodeCacheAdmin(admin.ModelAdmin):
    list_display = ("query", "label", "state_code", "country_code", "refreshed_at")
    search_fields = ("query", "label")


@admin.register(RouteCache)
class RouteCacheAdmin(admin.ModelAdmin):
    list_display = ("start_label", "finish_label", "distance_miles", "duration_minutes", "refreshed_at")
    search_fields = ("start_label", "finish_label", "cache_key")


# Register your models here.
