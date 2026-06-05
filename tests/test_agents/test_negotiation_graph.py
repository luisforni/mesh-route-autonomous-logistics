import pytest
from datetime import datetime, timedelta

from meshroute.graphs.negotiation_graph import negotiation_graph
from meshroute.models.geo import GeoPoint
from meshroute.models.package import Package, PackagePriority


@pytest.fixture
def package_dict() -> dict:
    pkg = Package(
        origin=GeoPoint(lat=40.41, lon=-3.70),
        destination=GeoPoint(lat=40.45, lon=-3.65),
        weight_kg=5.0,
        volume_m3=0.02,
        deadline=datetime.utcnow() + timedelta(hours=4),
        priority=PackagePriority.STANDARD,
        budget_eur=15.0,
    )
    return pkg.model_dump(mode="json")


@pytest.mark.asyncio
async def test_negotiation_no_bids_expires(package_dict: dict) -> None:
    state = {
        "package": package_dict,
        "negotiation": {},
        "bids": [],
        "routing_factor": 1.0,
        "result": "pending",
        "retries": 0,
    }
    result = await negotiation_graph.ainvoke(state)
    assert result["result"] == "expired"


@pytest.mark.asyncio
async def test_negotiation_accepts_valid_bid(package_dict: dict) -> None:
    bid = {
        "id": "test-bid-1",
        "package_id": package_dict["id"],
        "vehicle_id": "veh-1",
        "price_eur": 10.0,
        "estimated_delivery": (datetime.utcnow() + timedelta(hours=2)).isoformat(),
        "route_distance_km": 8.5,
        "confidence_score": 0.9,
        "created_at": datetime.utcnow().isoformat(),
    }
    state = {
        "package": package_dict,
        "negotiation": {},
        "bids": [bid],
        "routing_factor": 1.0,
        "result": "pending",
        "retries": 0,
    }
    result = await negotiation_graph.ainvoke(state)
    assert result["result"] == "accepted"
    assert result["negotiation"]["winning_bid_id"] == "test-bid-1"


@pytest.mark.asyncio
async def test_negotiation_rejects_over_budget(package_dict: dict) -> None:
    bid = {
        "id": "test-bid-2",
        "package_id": package_dict["id"],
        "vehicle_id": "veh-2",
        "price_eur": 99.0,
        "estimated_delivery": (datetime.utcnow() + timedelta(hours=3)).isoformat(),
        "route_distance_km": 20.0,
        "confidence_score": 0.7,
        "created_at": datetime.utcnow().isoformat(),
    }
    state = {
        "package": package_dict,
        "negotiation": {},
        "bids": [bid],
        "routing_factor": 1.0,
        "result": "pending",
        "retries": 0,
    }
    result = await negotiation_graph.ainvoke(state)
    assert result["result"] == "expired"
