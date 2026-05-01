from django.db import models

from core.constants import USA_STATE_CODES


class FuelPriceRecord(models.Model):
    opis_truckstop_id = models.PositiveIntegerField()
    truckstop_name = models.CharField(max_length=255)
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=120)
    state = models.CharField(max_length=8)
    rack_id = models.CharField(max_length=64)
    retail_price = models.DecimalField(max_digits=8, decimal_places=6)
    source_file = models.CharField(max_length=255)
    source_row_number = models.PositiveIntegerField()
    imported_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["opis_truckstop_id", "source_row_number"]
        unique_together = [("source_file", "source_row_number")]

    def __str__(self) -> str:
        return f"{self.opis_truckstop_id} - {self.truckstop_name}"


class FuelStation(models.Model):
    class GeocodeStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCESS = "success", "Success"
        FAILED = "failed", "Failed"

    opis_truckstop_id = models.PositiveIntegerField(unique=True)
    rack_id = models.CharField(max_length=64)
    display_name = models.CharField(max_length=255)
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=120)
    state = models.CharField(max_length=8)
    retail_price = models.DecimalField(max_digits=8, decimal_places=6)
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    geocode_status = models.CharField(
        max_length=20,
        choices=GeocodeStatus.choices,
        default=GeocodeStatus.PENDING,
    )
    geocode_provider = models.CharField(max_length=50, blank=True)
    geocode_error = models.TextField(blank=True)
    geocoded_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["state", "city", "display_name"]
        indexes = [
            models.Index(fields=["state", "city"]),
            models.Index(fields=["geocode_status"]),
        ]

    @property
    def is_usa_station(self) -> bool:
        return self.state in USA_STATE_CODES

    def __str__(self) -> str:
        return f"{self.display_name} ({self.city}, {self.state})"


class StationGeocodeTask(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    station = models.ForeignKey(FuelStation, related_name="tasks", on_delete=models.CASCADE)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    attempts = models.PositiveIntegerField(default=0)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["status", "created_at"])]


# Create your models here.
