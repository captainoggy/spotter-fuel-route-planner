from django.test import SimpleTestCase

from core.services.geo import GeoPoint, haversine_miles, project_point_onto_route


class GeoMathTests(SimpleTestCase):
    def test_haversine_distance_is_positive(self) -> None:
        a = GeoPoint(lat=32.7767, lon=-96.7970)
        b = GeoPoint(lat=33.4484, lon=-112.0740)
        self.assertGreater(haversine_miles(a, b), 0)

    def test_projection_returns_route_mile(self) -> None:
        route = [
            GeoPoint(lat=32.0, lon=-97.0),
            GeoPoint(lat=33.0, lon=-97.0),
            GeoPoint(lat=34.0, lon=-97.0),
        ]
        point = GeoPoint(lat=33.2, lon=-97.05)
        projection = project_point_onto_route(point, route)
        self.assertGreater(projection.route_mile, 0)
        self.assertLess(projection.distance_from_route_miles, 10)
