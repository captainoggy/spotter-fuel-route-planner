from __future__ import annotations

from dataclasses import dataclass

from core.constants import USA_STATE_CODES
from core.services.geo import GeoPoint, project_point_onto_route
from fuel.models import FuelStation


@dataclass(frozen=True)
class RouteStationCandidate:
    station_id: int
    opis_truckstop_id: int
    name: str
    address: str
    city: str
    state: str
    price_per_gallon: float
    latitude: float
    longitude: float
    route_mile: float
    detour_miles: float


class FuelStationRepository:
    def get_route_candidates(
        self,
        route_points: list[GeoPoint],
        corridor_miles: float,
        max_detour_miles: float,
    ) -> list[RouteStationCandidate]:
        queryset = FuelStation.objects.filter(
            geocode_status=FuelStation.GeocodeStatus.SUCCESS,
        ).exclude(latitude__isnull=True).exclude(longitude__isnull=True)

        candidates: list[RouteStationCandidate] = []
        for station in queryset.iterator():
            if station.state not in USA_STATE_CODES:
                continue
            point = GeoPoint(lat=float(station.latitude), lon=float(station.longitude))
            projection = project_point_onto_route(point, route_points)
            if projection.distance_from_route_miles > corridor_miles:
                continue
            if projection.distance_from_route_miles > max_detour_miles:
                continue
            candidates.append(
                RouteStationCandidate(
                    station_id=station.id,
                    opis_truckstop_id=station.opis_truckstop_id,
                    name=station.display_name,
                    address=station.address,
                    city=station.city,
                    state=station.state,
                    price_per_gallon=float(station.retail_price),
                    latitude=float(station.latitude),
                    longitude=float(station.longitude),
                    route_mile=projection.route_mile,
                    detour_miles=projection.distance_from_route_miles,
                )
            )
        return sorted(candidates, key=lambda candidate: (candidate.route_mile, candidate.price_per_gallon, candidate.opis_truckstop_id))

