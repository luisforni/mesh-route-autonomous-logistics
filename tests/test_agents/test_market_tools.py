import pytest

from meshroute.tools.market_tools import (
    calculate_transport_price,
    evaluate_bid_attractiveness,
    should_accept_offer,
)


def test_calculate_transport_price_basic() -> None:
    price = calculate_transport_price.invoke({
        "distance_km": 10.0,
        "cost_per_km": 0.5,
        "weight_kg": 5.0,
        "priority_multiplier": 1.0,
        "congestion_factor": 1.0,
    })
    assert price == pytest.approx(5.0, abs=0.01)


def test_calculate_transport_price_heavy_surcharge() -> None:
    price = calculate_transport_price.invoke({
        "distance_km": 10.0,
        "cost_per_km": 0.5,
        "weight_kg": 110.0,
        "priority_multiplier": 1.0,
        "congestion_factor": 1.0,
    })
    assert price > 5.0


def test_evaluate_bid_attractiveness_good_margin() -> None:
    score = evaluate_bid_attractiveness.invoke({
        "offered_price": 20.0,
        "vehicle_cost": 5.0,
        "distance_km": 40.0,
        "utilization_pct": 70.0,
    })
    assert 0.0 <= score <= 1.0
    assert score > 0.5


def test_should_accept_offer_urgent_within_budget() -> None:
    result = should_accept_offer.invoke({
        "package_budget": 20.0,
        "offered_price": 18.0,
        "time_urgency": 0.9,
        "alternatives_count": 5,
    })
    assert result is True


def test_should_accept_offer_over_budget() -> None:
    result = should_accept_offer.invoke({
        "package_budget": 10.0,
        "offered_price": 15.0,
        "time_urgency": 0.5,
        "alternatives_count": 3,
    })
    assert result is False
