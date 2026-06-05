from langchain_core.tools import tool


@tool
def calculate_transport_price(
    distance_km: float,
    cost_per_km: float,
    weight_kg: float,
    priority_multiplier: float = 1.0,
    congestion_factor: float = 1.0,
) -> float:
    """Calculate a fair transport price in EUR for a package."""
    base = distance_km * cost_per_km
    weight_surcharge = max(0.0, (weight_kg - 10) * 0.02)
    return round((base + weight_surcharge) * priority_multiplier * congestion_factor, 2)


@tool
def evaluate_bid_attractiveness(
    offered_price: float,
    vehicle_cost: float,
    distance_km: float,
    utilization_pct: float,
) -> float:
    """Score a bid from the vehicle's perspective (0-1). Higher = more attractive."""
    margin = (offered_price - vehicle_cost) / max(offered_price, 0.01)
    route_efficiency = min(1.0, distance_km / 50)
    fill_bonus = utilization_pct / 100
    score = 0.5 * margin + 0.3 * route_efficiency + 0.2 * fill_bonus
    return round(max(0.0, min(1.0, score)), 4)


@tool
def should_accept_offer(
    package_budget: float,
    offered_price: float,
    time_urgency: float,
    alternatives_count: int,
) -> bool:
    """Decide whether a package agent should accept a given price offer."""
    price_ok = offered_price <= package_budget
    urgency_threshold = max(0.0, 1.0 - time_urgency)
    # Accept immediately if urgent and within budget
    if time_urgency > 0.8 and price_ok:
        return True
    # Accept if price is significantly below budget and few alternatives exist
    price_ratio = offered_price / max(package_budget, 0.01)
    return price_ok and (price_ratio < urgency_threshold or alternatives_count <= 1)
