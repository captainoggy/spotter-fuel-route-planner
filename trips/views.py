from django.conf import settings
from rest_framework.permissions import AllowAny
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from routing.services.client import RoutingError, ValidationError
from trips.api.serializers import TripPlanRequestSerializer
from trips.models import TripPlanAudit
from trips.services.cache import TripPlanResponseCache
from trips.services.planner import TripPlanner


class TripPlanAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        serializer = TripPlanRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request_payload = dict(serializer.validated_data)
        response_cache = TripPlanResponseCache()
        cached_payload = response_cache.get(request_payload)
        if cached_payload:
            cached_payload.setdefault("meta", {})
            cached_payload["meta"]["request_cache"] = "hit"
            return Response(cached_payload, status=status.HTTP_200_OK)

        planner = TripPlanner()
        try:
            plan = planner.plan(**request_payload)
        except ValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except RoutingError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        payload = {
            "start": serializer.validated_data["start"],
            "finish": serializer.validated_data["finish"],
            "route": {
                "distance_miles": round(plan.route.distance_miles, 2),
                "duration_minutes": round(plan.route.duration_minutes, 2),
                "geojson": plan.route.route_geojson,
            },
            "vehicle": {
                "tank_range_miles": request_payload["tank_range_miles"],
                "mpg": request_payload["mpg"],
                "starting_fuel_percent": request_payload["starting_fuel_percent"],
            },
            "fuel_plan": {
                "total_cost_usd": plan.total_cost_usd,
                "total_gallons": plan.total_gallons,
                "total_trip_gallons_required": round(plan.route.distance_miles / request_payload["mpg"], 2),
                "stops": [
                    {
                        "opis_truckstop_id": stop.station.opis_truckstop_id,
                        "name": stop.station.name,
                        "address": stop.station.address,
                        "city": stop.station.city,
                        "state": stop.station.state,
                        "price_per_gallon": round(stop.station.price_per_gallon, 3),
                        "route_mile": round(stop.station.route_mile, 2),
                        "detour_miles": round(stop.station.detour_miles, 2),
                        "gallons_to_buy": stop.gallons_to_buy,
                        "cost_usd": stop.cost_usd,
                        "location": {
                            "lat": stop.station.latitude,
                            "lon": stop.station.longitude,
                        },
                    }
                    for stop in plan.fuel_stops
                ],
            },
            "meta": {
                "routing_provider": settings.ROUTING_PROVIDER,
                "geocoding_provider": settings.GEOCODING_PROVIDER,
                "request_cache": "miss",
            },
            "assumptions": plan.assumptions,
        }
        response_cache.set(request_payload, payload)
        TripPlanAudit.objects.create(
            start=payload["start"],
            finish=payload["finish"],
            request_payload=request_payload,
            response_payload=payload,
        )
        return Response(payload, status=status.HTTP_200_OK)
