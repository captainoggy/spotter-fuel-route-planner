from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from core.constants import USA_STATE_CODES
from fuel.models import FuelStation, StationGeocodeTask


class StationGeocodeQueue:
    def enqueue_pending(self, *, limit: int, states: list[str] | None = None) -> int:
        allowed_states = states or sorted(USA_STATE_CODES)
        queryset = FuelStation.objects.filter(
            geocode_status=FuelStation.GeocodeStatus.PENDING,
            state__in=allowed_states,
        ).exclude(tasks__status__in=[StationGeocodeTask.Status.PENDING, StationGeocodeTask.Status.PROCESSING])
        pending_station_ids = list(queryset.values_list("id", flat=True)[:limit])
        StationGeocodeTask.objects.bulk_create(
            [StationGeocodeTask(station_id=station_id) for station_id in pending_station_ids],
            ignore_conflicts=True,
        )
        return len(pending_station_ids)

    def claim_batch(self, *, batch_size: int, states: list[str] | None = None) -> list[StationGeocodeTask]:
        with transaction.atomic():
            queryset = StationGeocodeTask.objects.select_for_update(skip_locked=True).filter(
                status=StationGeocodeTask.Status.PENDING
            )
            if states:
                queryset = queryset.filter(station__state__in=states)
            tasks = list(queryset.order_by("created_at")[:batch_size])
            for task in tasks:
                task.status = StationGeocodeTask.Status.PROCESSING
                task.started_at = timezone.now()
                task.save(update_fields=["status", "started_at"])
        return tasks
