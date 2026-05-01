from __future__ import annotations

import math
from dataclasses import dataclass


EARTH_RADIUS_MILES = 3958.7613


@dataclass(frozen=True)
class GeoPoint:
    lat: float
    lon: float


@dataclass(frozen=True)
class RouteProjection:
    route_mile: float
    distance_from_route_miles: float
    snapped_point: GeoPoint


def haversine_miles(a: GeoPoint, b: GeoPoint) -> float:
    lat1 = math.radians(a.lat)
    lat2 = math.radians(b.lat)
    dlat = lat2 - lat1
    dlon = math.radians(b.lon - a.lon)
    hav = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * math.asin(math.sqrt(hav))


def _project_to_plane(point: GeoPoint, origin_lat: float) -> tuple[float, float]:
    x = math.radians(point.lon) * math.cos(math.radians(origin_lat)) * EARTH_RADIUS_MILES
    y = math.radians(point.lat) * EARTH_RADIUS_MILES
    return x, y


def project_point_onto_segment(point: GeoPoint, start: GeoPoint, end: GeoPoint) -> tuple[float, GeoPoint, float]:
    origin_lat = (start.lat + end.lat + point.lat) / 3
    px, py = _project_to_plane(point, origin_lat)
    ax, ay = _project_to_plane(start, origin_lat)
    bx, by = _project_to_plane(end, origin_lat)
    dx = bx - ax
    dy = by - ay
    segment_length_sq = dx * dx + dy * dy
    if segment_length_sq == 0:
        snapped = start
        return 0.0, snapped, math.dist((px, py), (ax, ay))
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / segment_length_sq))
    sx = ax + t * dx
    sy = ay + t * dy
    snapped = GeoPoint(
        lat=math.degrees(sy / EARTH_RADIUS_MILES),
        lon=math.degrees(sx / (EARTH_RADIUS_MILES * math.cos(math.radians(origin_lat)))),
    )
    return t, snapped, math.dist((px, py), (sx, sy))


def project_point_onto_route(point: GeoPoint, route_points: list[GeoPoint]) -> RouteProjection:
    if len(route_points) < 2:
        raise ValueError("Route must contain at least two points.")

    best_distance = float("inf")
    best_miles = 0.0
    best_snapped = route_points[0]
    miles_before_segment = 0.0

    for start, end in zip(route_points, route_points[1:]):
        segment_length = haversine_miles(start, end)
        ratio, snapped, distance = project_point_onto_segment(point, start, end)
        if distance < best_distance:
            best_distance = distance
            best_miles = miles_before_segment + segment_length * ratio
            best_snapped = snapped
        miles_before_segment += segment_length

    return RouteProjection(
        route_mile=best_miles,
        distance_from_route_miles=best_distance,
        snapped_point=best_snapped,
    )

