from django.db import models


class TripPlanAudit(models.Model):
    start = models.CharField(max_length=255)
    finish = models.CharField(max_length=255)
    request_payload = models.JSONField(default=dict)
    response_payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class TripPlanCacheEntry(models.Model):
    cache_key = models.CharField(max_length=128, unique=True)
    request_payload = models.JSONField(default=dict)
    response_payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    refreshed_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-refreshed_at"]


# Create your models here.
