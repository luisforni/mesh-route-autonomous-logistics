"""Package Agent – autonomous buyer in the transport market."""
from datetime import datetime
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import BaseTool

from meshroute.agents.base import BaseAgent
from meshroute.core.kafka_client import Topics, publish
from meshroute.core.redis_client import RedisStateStore
from meshroute.models.negotiation import Bid
from meshroute.models.package import Package, PackageStatus
from meshroute.tools.market_tools import should_accept_offer


class PackageAgent(BaseAgent):
    """One instance per package. Lifecycle: bid → negotiate → accept/reject → delivered."""

    def __init__(self, package: Package, store: RedisStateStore) -> None:
        super().__init__(agent_id=package.id, store=store)
        self.package = package

    async def run(self, context: dict[str, Any]) -> dict[str, Any]:
        bids: list[Bid] = context.get("bids", [])
        state = await self.load_state() or {}

        if not bids:
            self.log.info("no_bids_yet", status=self.package.status)
            return state

        time_urgency = max(0.0, min(1.0, 1.0 - self.package.time_budget_minutes / 180))

        winning_bid = await self._evaluate_bids(bids, time_urgency)
        if winning_bid is None:
            return state

        updated = {
            "status": PackageStatus.ASSIGNED,
            "assigned_vehicle_id": winning_bid.vehicle_id,
            "actual_cost_eur": winning_bid.price_eur,
        }
        await self.save_state(updated)
        await publish(
            Topics.PACKAGE_ASSIGNED,
            {
                "package_id": self.package.id,
                "vehicle_id": winning_bid.vehicle_id,
                "price_eur": winning_bid.price_eur,
                "estimated_delivery": winning_bid.estimated_delivery.isoformat(),
            },
            key=self.package.id,
        )
        self.log.info("package_assigned", vehicle_id=winning_bid.vehicle_id, price=winning_bid.price_eur)
        return updated

    async def _evaluate_bids(self, bids: list[Bid], time_urgency: float) -> Bid | None:
        affordable = [b for b in bids if b.price_eur <= self.package.budget_eur]
        if not affordable:
            self.log.warning("no_affordable_bids", budget=self.package.budget_eur)
            return None

        # Sort by price then confidence
        affordable.sort(key=lambda b: (b.price_eur, -b.confidence_score))
        best = affordable[0]

        accept = should_accept_offer.invoke({
            "package_budget": self.package.budget_eur,
            "offered_price": best.price_eur,
            "time_urgency": time_urgency,
            "alternatives_count": len(affordable),
        })

        if not accept:
            self.log.info("bid_rejected_wait_better", best_price=best.price_eur)
            return None

        # LLM sanity-check for edge cases (urgent or unusual packages)
        if self.package.is_urgent:
            best = await self._llm_tiebreak(affordable[:3], time_urgency)

        return best

    async def _llm_tiebreak(self, candidates: list[Bid], urgency: float) -> Bid:
        """Ask the LLM to pick the best bid among top candidates for urgent packages."""
        summary = "\n".join(
            f"- BidID {b.id}: €{b.price_eur:.2f}, {b.route_distance_km:.1f}km, confidence={b.confidence_score:.2f}"
            for b in candidates
        )
        messages = [
            SystemMessage(
                content=(
                    "You are a logistics optimizer. Given a list of transport bids for an URGENT package, "
                    "choose the best one balancing price and reliability. Respond ONLY with the BidID."
                )
            ),
            HumanMessage(
                content=f"Urgency level: {urgency:.2f}/1.0\nBids:\n{summary}\n\nBest BidID:"
            ),
        ]
        response = await self.llm.ainvoke(messages)
        chosen_id = response.content.strip()
        return next((b for b in candidates if b.id == chosen_id), candidates[0])
