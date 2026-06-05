"""Vehicle Agent – autonomous seller of transport capacity."""
from datetime import datetime, timedelta
from typing import Any

from meshroute.agents.base import BaseAgent
from meshroute.core.kafka_client import Topics, publish
from meshroute.core.redis_client import RedisStateStore
from meshroute.models.negotiation import Bid
from meshroute.models.package import Package
from meshroute.models.vehicle import Vehicle, VehicleStatus
from meshroute.tools.geo_tools import calculate_distance, haversine_km
from meshroute.tools.market_tools import calculate_transport_price, evaluate_bid_attractiveness


class VehicleAgent(BaseAgent):
    """One instance per physical vehicle. Maximises load and revenue per km."""

    def __init__(self, vehicle: Vehicle, store: RedisStateStore) -> None:
        super().__init__(agent_id=vehicle.id, store=store)
        self.vehicle = vehicle

    async def run(self, context: dict[str, Any]) -> dict[str, Any]:
        open_packages: list[Package] = context.get("open_packages", [])
        congestion_factor: float = context.get("congestion_factor", 1.0)

        state = await self.load_state() or {}
        generated_bids: list[dict] = []

        for pkg in open_packages:
            if not self.vehicle.can_carry(pkg.weight_kg, pkg.volume_m3):
                continue

            dist = haversine_km(self.vehicle.position, pkg.origin)
            dist_full = haversine_km(pkg.origin, pkg.destination)
            total_dist = dist + dist_full

            price = calculate_transport_price.invoke({
                "distance_km": total_dist,
                "cost_per_km": self.vehicle.cost_per_km_eur,
                "weight_kg": pkg.weight_kg,
                "priority_multiplier": 1.5 if pkg.is_urgent else 1.0,
                "congestion_factor": congestion_factor,
            })

            if price > pkg.budget_eur:
                continue

            attractiveness = evaluate_bid_attractiveness.invoke({
                "offered_price": price,
                "vehicle_cost": total_dist * self.vehicle.cost_per_km_eur,
                "distance_km": total_dist,
                "utilization_pct": self.vehicle.utilization_pct,
            })

            travel_minutes = int(total_dist / self.vehicle.speed_kmh * 60 * congestion_factor)
            estimated_delivery = datetime.utcnow() + timedelta(minutes=travel_minutes)

            bid = Bid(
                package_id=pkg.id,
                vehicle_id=self.vehicle.id,
                price_eur=price,
                estimated_delivery=estimated_delivery,
                route_distance_km=total_dist,
                confidence_score=attractiveness,
            )
            generated_bids.append(bid.model_dump(mode="json"))

            await publish(
                Topics.VEHICLE_BID,
                {
                    "bid_id": bid.id,
                    "package_id": pkg.id,
                    "vehicle_id": self.vehicle.id,
                    "price_eur": price,
                    "estimated_delivery": estimated_delivery.isoformat(),
                    "confidence_score": attractiveness,
                },
                key=self.vehicle.id,
            )

        state["bids_submitted"] = len(generated_bids)
        await self.save_state(state)
        self.log.info("bids_submitted", count=len(generated_bids))
        return state
