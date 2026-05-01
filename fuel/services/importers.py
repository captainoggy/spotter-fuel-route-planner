from __future__ import annotations

import csv
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from django.db import transaction

from fuel.models import FuelPriceRecord, FuelStation


@dataclass
class ImportSummary:
    raw_rows: int
    canonical_stations: int


class FuelPriceImporter:
    def __init__(self, source_path: str) -> None:
        self.source_path = Path(source_path)

    def run(self) -> ImportSummary:
        if not self.source_path.exists():
            raise FileNotFoundError(f"CSV file not found: {self.source_path}")

        with self.source_path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            rows = list(reader)

        with transaction.atomic():
            raw_rows = self._store_raw_rows(rows)
            canonical_stations = self._upsert_canonical_stations(rows)

        return ImportSummary(raw_rows=raw_rows, canonical_stations=canonical_stations)

    def _store_raw_rows(self, rows: list[dict[str, str]]) -> int:
        records = []
        for row_number, row in enumerate(rows, start=2):
            records.append(
                FuelPriceRecord(
                    opis_truckstop_id=int(row["OPIS Truckstop ID"]),
                    truckstop_name=row["Truckstop Name"].strip(),
                    address=row["Address"].strip(),
                    city=row["City"].strip(),
                    state=row["State"].strip(),
                    rack_id=row["Rack ID"].strip(),
                    retail_price=Decimal(row["Retail Price"]),
                    source_file=self.source_path.name,
                    source_row_number=row_number,
                )
            )
        FuelPriceRecord.objects.bulk_create(records, ignore_conflicts=True)
        return len(records)

    def _upsert_canonical_stations(self, rows: list[dict[str, str]]) -> int:
        canonical_rows: dict[int, dict[str, str]] = {}
        for row in rows:
            station_id = int(row["OPIS Truckstop ID"])
            existing = canonical_rows.get(station_id)
            if existing is None:
                canonical_rows[station_id] = row
                continue
            row_price = Decimal(row["Retail Price"])
            existing_price = Decimal(existing["Retail Price"])
            if row_price < existing_price:
                canonical_rows[station_id] = row
                continue
            if row_price == existing_price and len(row["Truckstop Name"]) > len(existing["Truckstop Name"]):
                canonical_rows[station_id] = row

        for row in canonical_rows.values():
            FuelStation.objects.update_or_create(
                opis_truckstop_id=int(row["OPIS Truckstop ID"]),
                defaults={
                    "rack_id": row["Rack ID"].strip(),
                    "display_name": row["Truckstop Name"].strip(),
                    "address": row["Address"].strip(),
                    "city": row["City"].strip(),
                    "state": row["State"].strip(),
                    "retail_price": Decimal(row["Retail Price"]),
                },
            )
        return len(canonical_rows)
