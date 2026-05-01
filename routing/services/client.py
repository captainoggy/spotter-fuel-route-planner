from __future__ import annotations

import hashlib
from decimal import Decimal
import logging
import time

import requests
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from core.services.geo import GeoPoint
from fuel.models import FuelStation
from routing.models import GeocodeCache, RouteCache
from routing.services.providers import GeocodedLocation, GeocodingProvider, RouteResult, RoutingProvider

logger = logging.getLogger(__name__)


class RoutingError(Exception):
    pass


class ValidationError(Exception):
    pass


class BaseProviderClient:
    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "Spotter/0.1 (ops@example.local)"})

    def _request(self, method: str, url: str, *, retry_key: str, **kwargs) -> requests.Response:
        last_exc: Exception | None = None
        for attempt in range(1, settings.PROVIDER_MAX_RETRIES + 1):
            try:
                response = self.session.request(
                    method,
                    url,
                    timeout=settings.PROVIDER_TIMEOUT_SECONDS,
                    **kwargs,
                )
                if response.status_code >= 500 and attempt < settings.PROVIDER_MAX_RETRIES:
                    time.sleep(0.5 * attempt)
                    continue
                return response
            except requests.RequestException as exc:
                last_exc = exc
                if attempt < settings.PROVIDER_MAX_RETRIES:
                    time.sleep(0.5 * attempt)
                    continue
        raise RoutingError(f"{retry_key} request failed: {last_exc}")


class OpenRouteServiceGeocoder(BaseProviderClient, GeocodingProvider):
    def __init__(self) -> None:
        super().__init__()
        self.api_key = settings.OPENROUTESERVICE_API_KEY
        self.base_url = settings.OPENROUTESERVICE_BASE_URL
        self.session.headers.update({"Authorization": self.api_key} if self.api_key else {})

    def _require_api_key(self) -> None:
        if not self.api_key:
            raise RoutingError("OPENROUTESERVICE_API_KEY is not configured.")

    def geocode_location(self, query: str) -> GeocodedLocation:
        normalized_query = " ".join(query.split()).strip().lower()
        cached = GeocodeCache.objects.filter(query=normalized_query).first()
        if cached:
            return GeocodedLocation(
                label=cached.label,
                point=GeoPoint(lat=float(cached.latitude), lon=float(cached.longitude)),
                state_code=cached.state_code,
                country_code=cached.country_code,
                raw_payload=cached.raw_payload,
            )

        self._require_api_key()
        response = self._request(
            "GET",
            f"{self.base_url}/geocode/search",
            retry_key="openrouteservice geocode",
            params={"text": query, "boundary.country": "US", "size": 1},
        )
        if response.status_code >= 400:
            raise RoutingError(f"Geocoding failed: {response.status_code} {response.text}")
        payload = response.json()
        features = payload.get("features", [])
        if not features:
            raise ValidationError(f"Could not geocode location: {query}")
        feature = features[0]
        props = feature.get("properties", {})
        lon, lat = feature["geometry"]["coordinates"]
        country_code = (props.get("country_a") or props.get("country_code") or "").upper()
        state_code = (props.get("region_a") or props.get("region") or "").upper()
        if country_code not in {"USA", "US"}:
            raise ValidationError(f"Location is outside the USA: {query}")
        GeocodeCache.objects.update_or_create(
            query=normalized_query,
            defaults={
                "label": props.get("label", query),
                "latitude": Decimal(str(lat)),
                "longitude": Decimal(str(lon)),
                "state_code": state_code,
                "country_code": country_code,
                "raw_payload": payload,
            },
        )
        return GeocodedLocation(
            label=props.get("label", query),
            point=GeoPoint(lat=lat, lon=lon),
            state_code=state_code,
            country_code=country_code,
            raw_payload=payload,
        )


class OpenRouteServiceRouter(BaseProviderClient, RoutingProvider):
    def __init__(self) -> None:
        super().__init__()
        self.api_key = settings.OPENROUTESERVICE_API_KEY
        self.base_url = settings.OPENROUTESERVICE_BASE_URL
        self.session.headers.update({"Authorization": self.api_key} if self.api_key else {})

    def _require_api_key(self) -> None:
        if not self.api_key:
            raise RoutingError("OPENROUTESERVICE_API_KEY is not configured.")

    def get_route(self, start: GeocodedLocation, finish: GeocodedLocation) -> RouteResult:
        cache_key = hashlib.sha256(
            f"{start.point.lat}:{start.point.lon}:{finish.point.lat}:{finish.point.lon}".encode("utf-8")
        ).hexdigest()
        cached = RouteCache.objects.filter(cache_key=cache_key).first()
        if cached:
            return RouteResult(
                distance_miles=float(cached.distance_miles),
                duration_minutes=float(cached.duration_minutes),
                route_geojson=cached.route_geojson,
                route_points=[GeoPoint(lat=lat, lon=lon) for lat, lon in cached.route_coordinates],
                raw_payload=cached.raw_payload,
            )

        self._require_api_key()
        payload = {
            "coordinates": [
                [start.point.lon, start.point.lat],
                [finish.point.lon, finish.point.lat],
            ],
            "instructions": False,
        }
        response = self._request(
            "POST",
            f"{self.base_url}/v2/directions/driving-car/geojson",
            retry_key="openrouteservice route",
            json=payload,
        )
        if response.status_code >= 400:
            raise RoutingError(f"Routing failed: {response.status_code} {response.text}")
        data = response.json()
        features = data.get("features", [])
        if not features:
            raise RoutingError("Route response did not include any features.")
        feature = features[0]
        summary = feature.get("properties", {}).get("summary", {})
        coords = feature.get("geometry", {}).get("coordinates", [])
        route_points = [GeoPoint(lat=lat, lon=lon) for lon, lat in coords]
        distance_miles = float(summary.get("distance", 0)) * 0.000621371
        duration_minutes = float(summary.get("duration", 0)) / 60
        RouteCache.objects.update_or_create(
            cache_key=cache_key,
            defaults={
                "start_label": start.label,
                "finish_label": finish.label,
                "distance_miles": Decimal(str(round(distance_miles, 3))),
                "duration_minutes": Decimal(str(round(duration_minutes, 2))),
                "route_geojson": feature,
                "route_coordinates": [[point.lat, point.lon] for point in route_points],
                "raw_payload": data,
            },
        )
        return RouteResult(
            distance_miles=distance_miles,
            duration_minutes=duration_minutes,
            route_geojson=feature,
            route_points=route_points,
            raw_payload=data,
        )


class NominatimGeocoder(BaseProviderClient, GeocodingProvider):
    def __init__(self) -> None:
        super().__init__()
        self.base_url = settings.NOMINATIM_BASE_URL or "https://nominatim.openstreetmap.org"

    def geocode_location(self, query: str) -> GeocodedLocation:
        normalized_query = " ".join(query.split()).strip().lower()
        cached = GeocodeCache.objects.filter(query=normalized_query).first()
        if cached:
            return GeocodedLocation(
                label=cached.label,
                point=GeoPoint(lat=float(cached.latitude), lon=float(cached.longitude)),
                state_code=cached.state_code,
                country_code=cached.country_code,
                raw_payload=cached.raw_payload,
            )
        throttle_key = "nominatim:last"
        last_called = cache.get(throttle_key)
        if last_called:
            elapsed = time.time() - last_called
            if elapsed < 1:
                time.sleep(1 - elapsed)
        response = self._request(
            "GET",
            f"{self.base_url}/search",
            retry_key="nominatim geocode",
            params={"q": query, "format": "jsonv2", "limit": 1, "countrycodes": "us"},
        )
        cache.set(throttle_key, time.time(), timeout=5)
        if response.status_code >= 400:
            raise RoutingError(f"Nominatim geocoding failed: {response.status_code} {response.text}")
        payload = response.json()
        if not payload:
            raise ValidationError(f"Could not geocode location: {query}")
        first = payload[0]
        lat = float(first["lat"])
        lon = float(first["lon"])
        address = first.get("address", {})
        state_code = address.get("state_code", "").upper()
        country_code = address.get("country_code", "").upper()
        if country_code != "US":
            raise ValidationError(f"Location is outside the USA: {query}")
        wrapped = {"features": payload}
        GeocodeCache.objects.update_or_create(
            query=normalized_query,
            defaults={
                "label": first.get("display_name", query),
                "latitude": Decimal(str(lat)),
                "longitude": Decimal(str(lon)),
                "state_code": state_code,
                "country_code": country_code,
                "raw_payload": wrapped,
            },
        )
        return GeocodedLocation(
            label=first.get("display_name", query),
            point=GeoPoint(lat=lat, lon=lon),
            state_code=state_code,
            country_code=country_code,
            raw_payload=wrapped,
        )


class CensusGeocoder(BaseProviderClient, GeocodingProvider):
    def __init__(self) -> None:
        super().__init__()
        self.base_url = settings.US_CENSUS_GEOCODER_BASE_URL

    def geocode_location(self, query: str) -> GeocodedLocation:
        normalized_query = " ".join(query.split()).strip().lower()
        cached = GeocodeCache.objects.filter(query=normalized_query).first()
        if cached:
            return GeocodedLocation(
                label=cached.label,
                point=GeoPoint(lat=float(cached.latitude), lon=float(cached.longitude)),
                state_code=cached.state_code,
                country_code=cached.country_code,
                raw_payload=cached.raw_payload,
            )
        response = self._request(
            "GET",
            f"{self.base_url}/geocoder/locations/onelineaddress",
            retry_key="census geocode",
            params={
                "address": query,
                "benchmark": "Public_AR_Current",
                "format": "json",
            },
        )
        if response.status_code >= 400:
            raise RoutingError(f"Census geocoding failed: {response.status_code} {response.text}")
        payload = response.json()
        matches = payload.get("result", {}).get("addressMatches", [])
        if not matches:
            raise ValidationError(f"Could not geocode location: {query}")
        first = matches[0]
        lat = float(first["coordinates"]["y"])
        lon = float(first["coordinates"]["x"])
        components = first.get("addressComponents", {})
        state_code = (components.get("state") or "").upper()
        GeocodeCache.objects.update_or_create(
            query=normalized_query,
            defaults={
                "label": first.get("matchedAddress", query),
                "latitude": Decimal(str(lat)),
                "longitude": Decimal(str(lon)),
                "state_code": state_code,
                "country_code": "US",
                "raw_payload": payload,
            },
        )
        return GeocodedLocation(
            label=first.get("matchedAddress", query),
            point=GeoPoint(lat=lat, lon=lon),
            state_code=state_code,
            country_code="US",
            raw_payload=payload,
        )


class OSRMRouter(BaseProviderClient, RoutingProvider):
    def __init__(self) -> None:
        super().__init__()
        self.base_url = settings.OSRM_BASE_URL or "https://router.project-osrm.org"

    def get_route(self, start: GeocodedLocation, finish: GeocodedLocation) -> RouteResult:
        cache_key = hashlib.sha256(
            f"osrm:{start.point.lat}:{start.point.lon}:{finish.point.lat}:{finish.point.lon}".encode("utf-8")
        ).hexdigest()
        cached = RouteCache.objects.filter(cache_key=cache_key).first()
        if cached:
            return RouteResult(
                distance_miles=float(cached.distance_miles),
                duration_minutes=float(cached.duration_minutes),
                route_geojson=cached.route_geojson,
                route_points=[GeoPoint(lat=lat, lon=lon) for lat, lon in cached.route_coordinates],
                raw_payload=cached.raw_payload,
            )
        url = (
            f"{self.base_url}/route/v1/driving/"
            f"{start.point.lon},{start.point.lat};{finish.point.lon},{finish.point.lat}"
        )
        response = self._request(
            "GET",
            url,
            retry_key="osrm route",
            params={"overview": "full", "geometries": "geojson"},
        )
        if response.status_code >= 400:
            raise RoutingError(f"OSRM routing failed: {response.status_code} {response.text}")
        data = response.json()
        routes = data.get("routes", [])
        if not routes:
            raise RoutingError("OSRM route response did not include any routes.")
        route = routes[0]
        coords = route.get("geometry", {}).get("coordinates", [])
        route_points = [GeoPoint(lat=lat, lon=lon) for lon, lat in coords]
        distance_miles = float(route.get("distance", 0)) * 0.000621371
        duration_minutes = float(route.get("duration", 0)) / 60
        route_geojson = {"type": "Feature", "geometry": route.get("geometry", {}), "properties": {"summary": route}}
        RouteCache.objects.update_or_create(
            cache_key=cache_key,
            defaults={
                "start_label": start.label,
                "finish_label": finish.label,
                "distance_miles": Decimal(str(round(distance_miles, 3))),
                "duration_minutes": Decimal(str(round(duration_minutes, 2))),
                "route_geojson": route_geojson,
                "route_coordinates": [[point.lat, point.lon] for point in route_points],
                "raw_payload": data,
            },
        )
        return RouteResult(
            distance_miles=distance_miles,
            duration_minutes=duration_minutes,
            route_geojson=route_geojson,
            route_points=route_points,
            raw_payload=data,
        )


class OpenRouteServiceClient:
    def __init__(self) -> None:
        geocoder_map: dict[str, GeocodingProvider] = {
            "openrouteservice": OpenRouteServiceGeocoder(),
            "census": CensusGeocoder(),
            "nominatim": NominatimGeocoder(),
        }
        router_map: dict[str, RoutingProvider] = {
            "openrouteservice": OpenRouteServiceRouter(),
            "osrm": OSRMRouter(),
        }
        self.primary_geocoder = geocoder_map[settings.GEOCODING_PROVIDER]
        self.primary_router = router_map[settings.ROUTING_PROVIDER]
        self.fallback_geocoder = geocoder_map.get("census") if settings.ENABLE_PROVIDER_FALLBACK else None
        self.fallback_router = router_map.get("osrm") if settings.ENABLE_PROVIDER_FALLBACK else None

    def geocode_location(self, query: str) -> GeocodedLocation:
        try:
            return self.primary_geocoder.geocode_location(query)
        except Exception as exc:
            if self.fallback_geocoder and self.fallback_geocoder is not self.primary_geocoder:
                logger.warning("Primary geocoder failed; using fallback", exc_info=exc)
                return self.fallback_geocoder.geocode_location(query)
            raise

    def get_route(self, start: GeocodedLocation, finish: GeocodedLocation) -> RouteResult:
        try:
            return self.primary_router.get_route(start, finish)
        except Exception as exc:
            if self.fallback_router and self.fallback_router is not self.primary_router:
                logger.warning("Primary router failed; using fallback", exc_info=exc)
                return self.fallback_router.get_route(start, finish)
            raise

    def geocode_station(self, station: FuelStation) -> None:
        location_text = f"{station.address}, {station.city}, {station.state}"
        geocoded = self.geocode_location(location_text)
        station.latitude = Decimal(str(geocoded.point.lat))
        station.longitude = Decimal(str(geocoded.point.lon))
        station.geocode_provider = settings.GEOCODING_PROVIDER
        station.geocode_status = FuelStation.GeocodeStatus.SUCCESS
        station.geocode_error = ""
        station.geocoded_at = timezone.now()
        station.save(
            update_fields=[
                "latitude",
                "longitude",
                "geocode_provider",
                "geocode_status",
                "geocode_error",
                "geocoded_at",
                "updated_at",
            ]
        )
