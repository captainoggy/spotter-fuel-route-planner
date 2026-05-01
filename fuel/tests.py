from decimal import Decimal
from pathlib import Path
import tempfile

from django.test import TestCase

from fuel.models import FuelStation
from fuel.services.importers import FuelPriceImporter


class FuelPriceImporterTests(TestCase):
    def test_canonical_station_keeps_lowest_price_over_longer_duplicate_name(self) -> None:
        csv_text = (
            "OPIS Truckstop ID,Truckstop Name,Address,City,State,Rack ID,Retail Price\n"
            "20,PILOT #1243,A,Gila Bend,AZ,930,3.899\n"
            "20,PILOT TRAVEL CENTER WITH A MUCH LONGER NAME,A,Gila Bend,AZ,930,4.999\n"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "fuel.csv"
            path.write_text(csv_text, encoding="utf-8")
            summary = FuelPriceImporter(str(path)).run()

        station = FuelStation.objects.get(opis_truckstop_id=20)
        self.assertEqual(summary.raw_rows, 2)
        self.assertEqual(summary.canonical_stations, 1)
        self.assertEqual(station.display_name, "PILOT #1243")
        self.assertEqual(station.retail_price, Decimal("3.899"))
