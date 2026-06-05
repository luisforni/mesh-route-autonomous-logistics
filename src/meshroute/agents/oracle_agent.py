"""Environmental Oracle Agent – injects real-time context into the mesh."""
import random
from datetime import datetime
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from meshroute.agents.base import BaseAgent
from meshroute.core.kafka_client import Topics, publish
from meshroute.core.redis_client import RedisStateStore
from meshroute.models.geo import GeoPoint


class EnvironmentalData(dict):
    pass


class OracleAgent(BaseAgent):
    """One per geographic region. Synthesises traffic, weather, and incidents."""

    def __init__(self, region: str, store: RedisStateStore) -> None:
        super().__init__(agent_id=f"oracle:{region}", store=store)
        self.region = region

    async def run(self, context: dict[str, Any]) -> dict[str, Any]:
        raw_data = await self._fetch_environmental_data(context)
        analysis = await self._synthesise(raw_data)

        payload = {
            "region": self.region,
            "timestamp": datetime.utcnow().isoformat(),
            "traffic_index": analysis["traffic_index"],
            "weather_penalty": analysis["weather_penalty"],
            "incidents": analysis["incidents"],
            "recommended_routing_factor": analysis["routing_factor"],
        }

        await self.save_state(payload)
        await publish(Topics.ORACLE_TRAFFIC, payload, key=self.region)

        self.log.info("oracle_broadcast", region=self.region, routing_factor=payload["recommended_routing_factor"])
        return payload

    async def _fetch_environmental_data(self, context: dict[str, Any]) -> dict[str, Any]:
        # In production: call traffic APIs, weather services, etc.
        # Simulate realistic variance for demonstration
        return {
            "traffic_flow": context.get("traffic_flow", random.uniform(0.3, 2.0)),
            "precipitation_mm": context.get("precipitation_mm", random.uniform(0, 20)),
            "incidents_reported": context.get("incidents", random.randint(0, 5)),
            "hour_of_day": datetime.utcnow().hour,
        }

    async def _synthesise(self, data: dict[str, Any]) -> dict[str, Any]:
        hour = data["hour_of_day"]
        peak = 1.4 if 7 <= hour <= 9 or 17 <= hour <= 20 else 1.0
        traffic_index = data["traffic_flow"] * peak
        weather_penalty = 1.0 + (data["precipitation_mm"] / 50)
        incidents = data["incidents_reported"]
        routing_factor = traffic_index * weather_penalty * (1 + 0.05 * incidents)

        # Use LLM only when anomalous conditions require narrative reasoning
        if routing_factor > 2.5 or incidents > 3:
            routing_factor = await self._llm_assess(data, routing_factor)

        return {
            "traffic_index": round(traffic_index, 3),
            "weather_penalty": round(weather_penalty, 3),
            "incidents": incidents,
            "routing_factor": round(routing_factor, 3),
        }

    async def _llm_assess(self, data: dict[str, Any], base_factor: float) -> float:
        messages = [
            SystemMessage(
                content=(
                    "You are a logistics routing expert. Given environmental conditions, "
                    "return a single float routing penalty factor (1.0 = normal, >1 = slower). "
                    "Respond ONLY with the number."
                )
            ),
            HumanMessage(
                content=(
                    f"Region: {self.region}\n"
                    f"Traffic flow: {data['traffic_flow']:.2f}\n"
                    f"Rain: {data['precipitation_mm']:.1f}mm\n"
                    f"Incidents: {data['incidents_reported']}\n"
                    f"Hour: {data['hour_of_day']}:00\n"
                    f"Base computed factor: {base_factor:.3f}\n\n"
                    "Adjusted routing factor:"
                )
            ),
        ]
        try:
            response = await self.llm.ainvoke(messages)
            return float(response.content.strip())
        except (ValueError, AttributeError):
            return base_factor
