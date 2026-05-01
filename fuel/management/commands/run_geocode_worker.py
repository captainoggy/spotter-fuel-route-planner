from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from fuel.models import StationGeocodeTask
from fuel.services.queue import StationGeocodeQueue
from routing.services.client import OpenRouteServiceClient


class Command(BaseCommand):
    help = "Run a lightweight database-backed worker for station geocoding."

    def add_arguments(self, parser) -> None:
        parser.add_argument("--batch-size", type=int, default=settings.GEOCODE_QUEUE_BATCH_SIZE)
        parser.add_argument("--once", action="store_true", help="Process one batch and exit.")

    def handle(self, *args, **options) -> None:
        client = OpenRouteServiceClient()
        queue = StationGeocodeQueue()
        batch_size = options["batch_size"]

        while True:
            tasks = queue.claim_batch(batch_size=batch_size)
            if not tasks:
                self.stdout.write("No pending tasks.")
                if options["once"]:
                    return
                break

            for task in tasks:
                try:
                    client.geocode_station(task.station)
                    task.status = StationGeocodeTask.Status.SUCCEEDED
                    task.error = ""
                except Exception as exc:  # pragma: no cover - worker resilience
                    task.status = StationGeocodeTask.Status.FAILED
                    task.error = str(exc)
                    task.station.geocode_status = task.station.GeocodeStatus.FAILED
                    task.station.geocode_error = str(exc)
                    task.station.save(update_fields=["geocode_status", "geocode_error", "updated_at"])
                task.attempts += 1
                task.finished_at = timezone.now()
                task.save(update_fields=["status", "error", "attempts", "finished_at"])

            if options["once"]:
                return

