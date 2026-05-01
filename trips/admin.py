from django.contrib import admin

from trips.models import TripPlanAudit, TripPlanCacheEntry


@admin.register(TripPlanAudit)
class TripPlanAuditAdmin(admin.ModelAdmin):
    list_display = ("start", "finish", "created_at")
    search_fields = ("start", "finish")


@admin.register(TripPlanCacheEntry)
class TripPlanCacheEntryAdmin(admin.ModelAdmin):
    list_display = ("cache_key", "created_at", "refreshed_at")
    search_fields = ("cache_key",)

# Register your models here.
