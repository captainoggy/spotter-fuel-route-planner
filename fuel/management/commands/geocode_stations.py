import time

from django.core.management.base import BaseCommand

from django.utils import timezone

from core.constants import USA_STATE_CODES
from fuel.models import StationGeocodeTask
from fuel.services.queue import StationGeocodeQueue
from routing.services.client import OpenRouteServiceClient


class Command(BaseCommand):
    help = "Geocode missing stations using the configured provider chain."

    def add_arguments(self, parser) -> None:
        parser.add_argument("--limit", type=int, default=100, help="Maximum number of stations to geocode.")
        parser.add_argument(
            "--states",
            default="",
            help="Optional comma-separated state codes to target, e.g. TX,NM,AZ.",
        )
        parser.add_argument(
            "--delay-seconds",
            type=float,
            default=0,
            help="Optional delay between provider calls to avoid free-tier rate limits.",
        )

    def handle(self, *args, **options) -> None:
        limit = options["limit"]
        states = [state.strip().upper() for state in options["states"].split(",") if state.strip()]
        invalid_states = sorted(set(states) - USA_STATE_CODES)
        if invalid_states:
            self.stderr.write(self.style.ERROR(f"Invalid state code(s): {', '.join(invalid_states)}"))
            return
        delay_seconds = options["delay_seconds"]
        client = OpenRouteServiceClient()
        queue = StationGeocodeQueue()
        queue.enqueue_pending(limit=limit, states=states or None)
        tasks = queue.claim_batch(batch_size=limit, states=states or None)

        geocoded = 0
        failed = 0
        for task in tasks:
            try:
                station = task.station
                client.geocode_station(station)
                task.status = StationGeocodeTask.Status.SUCCEEDED
                task.error = ""
                task.attempts += 1
                task.finished_at = timezone.now()
                task.save(update_fields=["status", "error", "attempts", "finished_at"])
                geocoded += 1
            except Exception as exc:  # pragma: no cover - management resilience
                station = task.station
                station.geocode_status = station.GeocodeStatus.FAILED
                station.geocode_error = str(exc)
                station.save(update_fields=["geocode_status", "geocode_error", "updated_at"])
                task.status = StationGeocodeTask.Status.FAILED
                task.error = str(exc)
                task.attempts += 1
                task.finished_at = timezone.now()
                task.save(update_fields=["status", "error", "attempts", "finished_at"])
                failed += 1
            if delay_seconds and task != tasks[-1]:
                time.sleep(delay_seconds)

        self.stdout.write(self.style.SUCCESS(f"Geocoded={geocoded}, failed={failed}"))
