from django.conf import settings
from django.core.management.base import BaseCommand

from fuel.services.queue import StationGeocodeQueue


class Command(BaseCommand):
    help = "Create background geocode tasks for stations that still need coordinates."

    def add_arguments(self, parser) -> None:
        parser.add_argument("--limit", type=int, default=settings.GEOCODE_QUEUE_BATCH_SIZE)

    def handle(self, *args, **options) -> None:
        created = StationGeocodeQueue().enqueue_pending(limit=options["limit"])
        self.stdout.write(self.style.SUCCESS(f"Enqueued {created} station geocoding tasks."))

