import math

from langchain_core.tools import tool

from meshroute.models.geo import GeoPoint, Route


def haversine_km(a: GeoPoint, b: GeoPoint) -> float:
    """Great-circle distance between two geo points in km."""
    R = 6371.0
    lat1, lon1 = math.radians(a.lat), math.radians(a.lon)
    lat2, lon2 = math.radians(b.lat), math.radians(b.lon)
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


def estimate_travel_minutes(distance_km: float, speed_kmh: float, congestion_factor: float = 1.0) -> int:
    if speed_kmh <= 0:
        return 9999
    return int((distance_km / speed_kmh) * 60 * congestion_factor)


@tool
def calculate_distance(origin_lat: float, origin_lon: float, dest_lat: float, dest_lon: float) -> float:
    """Calculate the haversine distance in km between two coordinates."""
    a = GeoPoint(lat=origin_lat, lon=origin_lon)
    b = GeoPoint(lat=dest_lat, lon=dest_lon)
    return round(haversine_km(a, b), 3)


@tool
def build_direct_route(
    origin_lat: float,
    origin_lon: float,
    dest_lat: float,
    dest_lon: float,
    speed_kmh: float,
) -> dict:
    """Build a direct route between two points and estimate travel time."""
    a = GeoPoint(lat=origin_lat, lon=origin_lon)
    b = GeoPoint(lat=dest_lat, lon=dest_lon)
    dist = haversine_km(a, b)
    minutes = estimate_travel_minutes(dist, speed_kmh)
    route = Route(waypoints=[a, b], distance_km=dist, estimated_minutes=minutes)
    return route.model_dump()


@tool
def find_nearest_hub(
    vehicle_lat: float,
    vehicle_lon: float,
    hubs: list[dict],
) -> dict | None:
    """Return the nearest hub dict from a list of hub dicts with lat/lon fields."""
    if not hubs:
        return None
    vp = GeoPoint(lat=vehicle_lat, lon=vehicle_lon)
    return min(
        hubs,
        key=lambda h: haversine_km(vp, GeoPoint(lat=h["position"]["lat"], lon=h["position"]["lon"])),
    )
