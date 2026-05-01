from django.test import Client, SimpleTestCase, override_settings

from fuel.services.repository import RouteStationCandidate
from trips.api.serializers import TripPlanRequestSerializer
from trips.services.planner import TripPlanner


class TripPlannerTests(SimpleTestCase):
    def setUp(self) -> None:
        self.planner = TripPlanner()

    def test_route_within_initial_range_needs_no_stops(self) -> None:
        stops, total_cost, gallons = self.planner._build_plan(
            candidates=[],
            total_trip_miles=320,
            tank_range_miles=500,
            mpg=10,
            initial_range_miles=500,
        )
        self.assertEqual(stops, [])
        self.assertEqual(total_cost, 0.0)
        self.assertEqual(gallons, 0.0)

    def test_planner_prefers_cheaper_forward_stop(self) -> None:
        candidates = [
            RouteStationCandidate(1, 101, "Alpha", "A", "City", "TX", 3.60, 0, 0, 300, 2),
            RouteStationCandidate(2, 102, "Bravo", "B", "City", "TX", 3.10, 0, 0, 460, 2),
            RouteStationCandidate(3, 103, "Charlie", "C", "City", "TX", 3.90, 0, 0, 780, 2),
        ]
        stops, total_cost, gallons = self.planner._build_plan(
            candidates=candidates,
            total_trip_miles=900,
            tank_range_miles=500,
            mpg=10,
            initial_range_miles=500,
        )
        self.assertGreaterEqual(len(stops), 1)
        self.assertEqual(stops[0].station.opis_truckstop_id, 102)
        self.assertGreater(total_cost, 0)
        self.assertGreater(gallons, 0)

    def test_planner_fills_at_current_station_when_no_cheaper_stop_is_reachable(self) -> None:
        candidates = [
            RouteStationCandidate(1, 101, "Cheap", "A", "City", "TX", 2.00, 0, 0, 300, 2),
            RouteStationCandidate(2, 102, "Expensive", "B", "City", "TX", 4.00, 0, 0, 600, 2),
        ]
        stops, total_cost, gallons = self.planner._build_plan(
            candidates=candidates,
            total_trip_miles=900,
            tank_range_miles=500,
            mpg=10,
            initial_range_miles=500,
        )
        self.assertEqual([stop.station.opis_truckstop_id for stop in stops], [101, 102])
        self.assertEqual(stops[0].gallons_to_buy, 30)
        self.assertEqual(stops[1].gallons_to_buy, 10)
        self.assertEqual(total_cost, 100)
        self.assertEqual(gallons, 40)


class TripPlanValidationTests(SimpleTestCase):
    def test_start_and_finish_must_differ(self) -> None:
        serializer = TripPlanRequestSerializer(
            data={"start": "Dallas, TX", "finish": "Dallas, TX", "tank_range_miles": 500, "mpg": 10, "starting_fuel_percent": 100}
        )
        self.assertFalse(serializer.is_valid())


class ReadinessAndRateLimitTests(SimpleTestCase):
    @override_settings(API_RATE_LIMIT_REQUESTS=1, API_RATE_LIMIT_WINDOW_SECONDS=60)
    def test_api_rate_limit_can_block_second_request(self) -> None:
        client = Client(REMOTE_ADDR="203.0.113.5")
        first = client.get("/health/")
        second = client.post(
            "/api/v1/trips/plan/",
            data="{}",
            content_type="application/json",
        )
        third = client.post(
            "/api/v1/trips/plan/",
            data="{}",
            content_type="application/json",
        )
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 400)
        self.assertEqual(third.status_code, 429)


# Create your tests here.
