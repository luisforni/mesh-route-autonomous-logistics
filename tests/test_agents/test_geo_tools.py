import pytest

from meshroute.models.geo import GeoPoint
from meshroute.tools.geo_tools import estimate_travel_minutes, haversine_km


def test_haversine_same_point() -> None:
    p = GeoPoint(lat=40.4168, lon=-3.7038)
    assert haversine_km(p, p) == pytest.approx(0.0, abs=1e-6)


def test_haversine_madrid_barcelona() -> None:
    madrid = GeoPoint(lat=40.4168, lon=-3.7038)
    barcelona = GeoPoint(lat=41.3851, lon=2.1734)
    dist = haversine_km(madrid, barcelona)
    assert 500 < dist < 650


def test_estimate_travel_minutes_normal() -> None:
    minutes = estimate_travel_minutes(distance_km=100, speed_kmh=60)
    assert minutes == 100


def test_estimate_travel_minutes_congestion() -> None:
    minutes = estimate_travel_minutes(distance_km=50, speed_kmh=60, congestion_factor=2.0)
    assert minutes == 100


def test_estimate_travel_minutes_zero_speed() -> None:
    assert estimate_travel_minutes(0, 0) == 9999
