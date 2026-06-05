"""Hub/Node Agent – manages physical warehouse capacity and dynamic pricing."""
from typing import Any

from meshroute.agents.base import BaseAgent
from meshroute.core.kafka_client import Topics, publish
from meshroute.core.redis_client import RedisStateStore
from meshroute.models.hub import Hub, HubStatus


class HubAgent(BaseAgent):
    """One instance per logistics hub. Controls congestion pricing."""

    def __init__(self, hub: Hub, store: RedisStateStore) -> None:
        super().__init__(agent_id=hub.id, store=store)
        self.hub = hub

    async def run(self, context: dict[str, Any]) -> dict[str, Any]:
        arrivals: int = context.get("arrivals", 0)
        departures: int = context.get("departures", 0)
        traffic_index: float = context.get("traffic_index", 1.0)

        self.hub.current_packages = max(0, self.hub.current_packages + arrivals - departures)
        self.hub.update_dynamic_pricing()

        # Apply external traffic pressure
        if traffic_index > 1.5:
            self.hub.dynamic_multiplier *= 1.2

        state = {
            "hub_id": self.hub.id,
            "congestion_ratio": round(self.hub.congestion_ratio, 3),
            "dynamic_multiplier": round(self.hub.dynamic_multiplier, 3),
            "effective_rate_eur_h": round(self.hub.effective_rate_eur_h, 4),
            "status": self.hub.status,
            "current_packages": self.hub.current_packages,
        }

        await self.save_state(state)
        await publish(
            Topics.HUB_CONGESTION,
            state,
            key=self.hub.id,
        )

        self.log.info(
            "hub_updated",
            ratio=state["congestion_ratio"],
            multiplier=state["dynamic_multiplier"],
            status=self.hub.status,
        )
        return state

    async def admit_package(self, package_id: str) -> bool:
        if self.hub.status == HubStatus.FULL:
            self.log.warning("hub_full_rejected", package_id=package_id)
            return False
        self.hub.current_packages += 1
        self.hub.update_dynamic_pricing()
        await self.save_state({"current_packages": self.hub.current_packages})
        return True

    async def release_package(self, package_id: str) -> None:
        self.hub.current_packages = max(0, self.hub.current_packages - 1)
        self.hub.update_dynamic_pricing()
        await self.save_state({"current_packages": self.hub.current_packages})
