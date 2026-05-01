from django.db import models


class GeocodeCache(models.Model):
    query = models.CharField(max_length=255, unique=True)
    label = models.CharField(max_length=255)
    latitude = models.DecimalField(max_digits=10, decimal_places=7)
    longitude = models.DecimalField(max_digits=10, decimal_places=7)
    state_code = models.CharField(max_length=8, blank=True)
    country_code = models.CharField(max_length=8, blank=True)
    raw_payload = models.JSONField(default=dict)
    refreshed_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["query"]


class RouteCache(models.Model):
    cache_key = models.CharField(max_length=128, unique=True)
    start_label = models.CharField(max_length=255)
    finish_label = models.CharField(max_length=255)
    distance_miles = models.DecimalField(max_digits=12, decimal_places=3)
    duration_minutes = models.DecimalField(max_digits=12, decimal_places=2)
    route_geojson = models.JSONField(default=dict)
    route_coordinates = models.JSONField(default=list)
    raw_payload = models.JSONField(default=dict)
    refreshed_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["cache_key"]


# Create your models here.
