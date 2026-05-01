from __future__ import annotations

from dataclasses import dataclass

from django.conf import settings

from fuel.services.repository import FuelStationRepository, RouteStationCandidate
from routing.services.client import OpenRouteServiceClient, RouteResult, ValidationError


@dataclass(frozen=True)
class FuelStop:
    station: RouteStationCandidate
    gallons_to_buy: float
    cost_usd: float
    remaining_range_after_stop: float


@dataclass(frozen=True)
class TripPlan:
    route: RouteResult
    fuel_stops: list[FuelStop]
    total_cost_usd: float
    total_gallons: float
    assumptions: list[str]


class TripPlanner:
    def __init__(
        self,
        routing_client: OpenRouteServiceClient | None = None,
        station_repository: FuelStationRepository | None = None,
    ) -> None:
        self.routing_client = routing_client or OpenRouteServiceClient()
        self.station_repository = station_repository or FuelStationRepository()

    def plan(
        self,
        *,
        start: str,
        finish: str,
        tank_range_miles: int,
        mpg: int,
        starting_fuel_percent: int,
    ) -> TripPlan:
        start_location = self.routing_client.geocode_location(start)
        finish_location = self.routing_client.geocode_location(finish)
        route = self.routing_client.get_route(start_location, finish_location)
        if route.distance_miles <= 0:
            raise ValidationError("Route distance must be positive.")

        initial_range_miles = tank_range_miles * (starting_fuel_percent / 100)
        candidates = self.station_repository.get_route_candidates(
            route_points=route.route_points,
            corridor_miles=settings.FUEL_ROUTE_CORRIDOR_MILES,
            max_detour_miles=settings.FUEL_MAX_DETOUR_MILES,
        )
        stops, total_cost_usd, total_gallons = self._build_plan(
            candidates=candidates,
            total_trip_miles=route.distance_miles,
            tank_range_miles=float(tank_range_miles),
            mpg=float(mpg),
            initial_range_miles=float(initial_range_miles),
        )
        return TripPlan(
            route=route,
            fuel_stops=stops,
            total_cost_usd=round(total_cost_usd, 2),
            total_gallons=round(total_gallons, 2),
            assumptions=[
                "Vehicle starts with the provided starting fuel percentage.",
                "Fuel cost includes planned purchases at selected route-adjacent stations.",
                "Stations more than the configured route corridor are excluded from optimization.",
            ],
        )

    def _build_plan(
        self,
        *,
        candidates: list[RouteStationCandidate],
        total_trip_miles: float,
        tank_range_miles: float,
        mpg: float,
        initial_range_miles: float,
    ) -> tuple[list[FuelStop], float, float]:
        if total_trip_miles <= initial_range_miles:
            return [], 0.0, 0.0

        viable = self._compute_viable_candidates(candidates, total_trip_miles, tank_range_miles)
        first_candidates = [candidate for candidate in viable if candidate.route_mile <= initial_range_miles]
        if not first_candidates:
            raise ValidationError("No reachable fuel station exists within the initial driving range.")

        best_result: tuple[list[FuelStop], float, float] | None = None
        for candidate in first_candidates:
            result = self._simulate_from_candidate(
                first_candidate=candidate,
                viable_candidates=viable,
                total_trip_miles=total_trip_miles,
                tank_range_miles=tank_range_miles,
                mpg=mpg,
                initial_range_miles=initial_range_miles,
            )
            if result is None:
                continue
            if best_result is None or result[1] < best_result[1]:
                best_result = result

        if best_result is None:
            raise ValidationError("The destination cannot be reached with the available stations and fuel range.")
        return best_result

    def _compute_viable_candidates(
        self,
        candidates: list[RouteStationCandidate],
        total_trip_miles: float,
        tank_range_miles: float,
    ) -> list[RouteStationCandidate]:
        viable_positions = [total_trip_miles]
        viable: list[RouteStationCandidate] = []
        for candidate in sorted(candidates, key=lambda item: item.route_mile, reverse=True):
            if any(0 < target - candidate.route_mile <= tank_range_miles for target in viable_positions):
                viable.append(candidate)
                viable_positions.append(candidate.route_mile)
        return sorted(viable, key=lambda item: item.route_mile)

    def _simulate_from_candidate(
        self,
        *,
        first_candidate: RouteStationCandidate,
        viable_candidates: list[RouteStationCandidate],
        total_trip_miles: float,
        tank_range_miles: float,
        mpg: float,
        initial_range_miles: float,
    ) -> tuple[list[FuelStop], float, float] | None:
        current_candidate = first_candidate
        fuel_remaining = initial_range_miles - first_candidate.route_mile
        total_cost = 0.0
        total_gallons = 0.0
        stops: list[FuelStop] = []

        while True:
            distance_to_destination = total_trip_miles - current_candidate.route_mile
            if distance_to_destination <= fuel_remaining:
                return stops, total_cost, total_gallons

            reachable = [
                candidate for candidate in viable_candidates
                if candidate.route_mile > current_candidate.route_mile
                and candidate.route_mile - current_candidate.route_mile <= tank_range_miles
            ]
            if not reachable and distance_to_destination > tank_range_miles:
                return None

            cheaper = next(
                (
                    candidate for candidate in reachable
                    if candidate.price_per_gallon < current_candidate.price_per_gallon
                ),
                None,
            )

            if distance_to_destination <= tank_range_miles:
                target_distance = distance_to_destination
                next_candidate = None
            elif cheaper:
                target_distance = cheaper.route_mile - current_candidate.route_mile
                next_candidate = cheaper
            else:
                if not reachable:
                    return None
                next_candidate = min(
                    reachable,
                    key=lambda candidate: (candidate.price_per_gallon, -candidate.route_mile),
                )
                target_distance = next_candidate.route_mile - current_candidate.route_mile

            if cheaper or distance_to_destination <= tank_range_miles:
                purchase_range = max(0.0, target_distance - fuel_remaining)
            else:
                purchase_range = tank_range_miles - fuel_remaining

            gallons = purchase_range / mpg
            cost = gallons * current_candidate.price_per_gallon
            fuel_remaining = fuel_remaining + purchase_range - target_distance

            if gallons > 0:
                stops.append(
                    FuelStop(
                        station=current_candidate,
                        gallons_to_buy=round(gallons, 2),
                        cost_usd=round(cost, 2),
                        remaining_range_after_stop=round(fuel_remaining, 2),
                    )
                )
                total_cost += cost
                total_gallons += gallons

            if next_candidate is None:
                return stops, total_cost, total_gallons

            current_candidate = next_candidate
