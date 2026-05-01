from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from core.services.geo import GeoPoint


@dataclass(frozen=True)
class GeocodedLocation:
    label: str
    point: GeoPoint
    state_code: str
    country_code: str
    raw_payload: dict


@dataclass(frozen=True)
class RouteResult:
    distance_miles: float
    duration_minutes: float
    route_geojson: dict
    route_points: list[GeoPoint]
    raw_payload: dict


class GeocodingProvider(ABC):
    @abstractmethod
    def geocode_location(self, query: str) -> GeocodedLocation:
        raise NotImplementedError


class RoutingProvider(ABC):
    @abstractmethod
    def get_route(self, start: GeocodedLocation, finish: GeocodedLocation) -> RouteResult:
        raise NotImplementedError
