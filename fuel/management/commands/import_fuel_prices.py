from django.core.management.base import BaseCommand, CommandError

from fuel.services.importers import FuelPriceImporter


class Command(BaseCommand):
    help = "Import the provided fuel price CSV and normalize it into canonical fuel stations."

    def add_arguments(self, parser) -> None:
        parser.add_argument("csv_path", help="Absolute or relative path to the fuel price CSV.")

    def handle(self, *args, **options) -> None:
        csv_path = options["csv_path"]
        try:
            summary = FuelPriceImporter(csv_path).run()
        except FileNotFoundError as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(
            self.style.SUCCESS(
                f"Imported {summary.raw_rows} raw rows and upserted {summary.canonical_stations} canonical stations."
            )
        )

