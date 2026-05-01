from __future__ import annotations

import hashlib
import json

from django.core.cache import cache

from fuel.models import FuelStation
from trips.models import TripPlanCacheEntry


class TripPlanResponseCache:
    def build_cache_key(self, request_payload: dict) -> str:
        latest_station = FuelStation.objects.order_by("-updated_at").values_list("updated_at", flat=True).first()
        canonical = {
            "request": request_payload,
            "station_snapshot": latest_station.isoformat() if latest_station else "none",
        }
        digest = hashlib.sha256(json.dumps(canonical, sort_keys=True).encode("utf-8")).hexdigest()
        return f"trip-plan:{digest}"

    def get(self, request_payload: dict) -> dict | None:
        cache_key = self.build_cache_key(request_payload)
        cached = cache.get(cache_key)
        if cached:
            return cached
        persisted = TripPlanCacheEntry.objects.filter(cache_key=cache_key).values_list("response_payload", flat=True).first()
        if persisted:
            cache.set(cache_key, persisted, timeout=3600)
            return persisted
        return None

    def set(self, request_payload: dict, response_payload: dict) -> None:
        cache_key = self.build_cache_key(request_payload)
        cache.set(cache_key, response_payload, timeout=3600)
        TripPlanCacheEntry.objects.update_or_create(
            cache_key=cache_key,
            defaults={
                "request_payload": request_payload,
                "response_payload": response_payload,
            },
        )
