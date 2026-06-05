import pytest

from meshroute.models.geo import GeoPoint
from meshroute.models.hub import Hub, HubStatus


@pytest.fixture
def hub() -> Hub:
    return Hub(
        name="Test Hub",
        position=GeoPoint(lat=40.41, lon=-3.70),
        capacity_packages=100,
        base_storage_rate_eur_h=0.05,
    )


def test_hub_congestion_ratio_empty(hub: Hub) -> None:
    assert hub.congestion_ratio == 0.0


def test_hub_dynamic_pricing_low_load(hub: Hub) -> None:
    hub.current_packages = 30
    hub.update_dynamic_pricing()
    assert hub.dynamic_multiplier == pytest.approx(0.8)
    assert hub.status == HubStatus.OPERATIONAL


def test_hub_dynamic_pricing_congested(hub: Hub) -> None:
    hub.current_packages = 85
    hub.update_dynamic_pricing()
    assert hub.dynamic_multiplier == pytest.approx(2.5)
    assert hub.status == HubStatus.CONGESTED


def test_hub_dynamic_pricing_full(hub: Hub) -> None:
    hub.current_packages = 99
    hub.update_dynamic_pricing()
    assert hub.dynamic_multiplier == pytest.approx(5.0)
    assert hub.status == HubStatus.FULL
