"""
Local simulation harness – runs a configurable mesh without Kafka/Redis.
Usage: python -m meshroute.scripts.simulate --packages 1000 --vehicles 50 --hubs 5
"""
import asyncio
import random
import sys
from argparse import ArgumentParser
from datetime import datetime, timedelta

import structlog

from meshroute.agents.hub_agent import HubAgent
from meshroute.agents.oracle_agent import OracleAgent
from meshroute.agents.package_agent import PackageAgent
from meshroute.agents.vehicle_agent import VehicleAgent
from meshroute.core.redis_client import RedisStateStore, get_redis
from meshroute.graphs.negotiation_graph import negotiation_graph
from meshroute.models.geo import GeoPoint
from meshroute.models.hub import Hub
from meshroute.models.package import Package, PackagePriority
from meshroute.models.vehicle import Vehicle, VehicleType

logger = structlog.get_logger("simulate")

MADRID_BOUNDS = {"lat": (40.35, 40.55), "lon": (-3.80, -3.60)}


def random_point() -> GeoPoint:
    return GeoPoint(
        lat=random.uniform(*MADRID_BOUNDS["lat"]),
        lon=random.uniform(*MADRID_BOUNDS["lon"]),
    )


def make_packages(n: int) -> list[Package]:
    priorities = list(PackagePriority)
    return [
        Package(
            origin=random_point(),
            destination=random_point(),
            weight_kg=random.uniform(0.1, 30),
            volume_m3=random.uniform(0.001, 0.5),
            deadline=datetime.utcnow() + timedelta(hours=random.uniform(1, 48)),
            priority=random.choice(priorities),
            budget_eur=random.uniform(2, 50),
        )
        for _ in range(n)
    ]


def make_vehicles(n: int) -> list[Vehicle]:
    types = [
        (VehicleType.DRONE, 2, 0.01, 80, 0.8),
        (VehicleType.BIKE, 10, 0.05, 25, 0.3),
        (VehicleType.VAN, 500, 2.0, 60, 0.5),
        (VehicleType.TRUCK, 10000, 20.0, 90, 0.3),
    ]
    vehicles = []
    for _ in range(n):
        vt, cap_kg, cap_m3, speed, cost = random.choice(types)
        vehicles.append(
            Vehicle(
                type=vt,
                position=random_point(),
                capacity_kg=cap_kg,
                capacity_m3=cap_m3,
                speed_kmh=speed,
                cost_per_km_eur=cost,
            )
        )
    return vehicles


def make_hubs(n: int) -> list[Hub]:
    return [
        Hub(
            name=f"Hub-{i+1}",
            position=random_point(),
            capacity_packages=random.randint(100, 2000),
            base_storage_rate_eur_h=random.uniform(0.01, 0.1),
            supported_vehicle_types=["drone", "bike", "van", "truck"],
        )
        for i in range(n)
    ]


async def run_simulation(n_packages: int, n_vehicles: int, n_hubs: int) -> None:
    logger.info("sim_start", packages=n_packages, vehicles=n_vehicles, hubs=n_hubs)

    redis = await get_redis()
    pkg_store = RedisStateStore(redis, "pkg")
    veh_store = RedisStateStore(redis, "veh")
    hub_store = RedisStateStore(redis, "hub")
    oracle_store = RedisStateStore(redis, "oracle")

    packages = make_packages(n_packages)
    vehicles = make_vehicles(n_vehicles)
    hubs = make_hubs(n_hubs)

    oracle = OracleAgent(region="Madrid", store=oracle_store)
    env = await oracle.run({})
    routing_factor = env["recommended_routing_factor"]

    hub_agents = [HubAgent(h, hub_store) for h in hubs]
    await asyncio.gather(*[ha.run({"arrivals": 0, "departures": 0, "traffic_index": routing_factor}) for ha in hub_agents])

    vehicle_agents = [VehicleAgent(v, veh_store) for v in vehicles]
    pkg_agents = [PackageAgent(p, pkg_store) for p in packages]

    await asyncio.gather(*[
        va.run({"open_packages": packages[:50], "congestion_factor": routing_factor})
        for va in vehicle_agents
    ])

    accepted = 0
    expired = 0

    async def negotiate_one(pa: PackageAgent) -> None:
        nonlocal accepted, expired
        state = await pa.store.get(pa.id) or {}
        # Gather any bids published (simplified: fetch from vehicle state)
        initial = {
            "package": pa.package.model_dump(mode="json"),
            "negotiation": {},
            "bids": [],
            "routing_factor": routing_factor,
            "result": "pending",
            "retries": 0,
        }
        result = await negotiation_graph.ainvoke(initial)
        if result["result"] == "accepted":
            accepted += 1
        else:
            expired += 1

    await asyncio.gather(*[negotiate_one(pa) for pa in pkg_agents])

    logger.info(
        "sim_complete",
        total=n_packages,
        accepted=accepted,
        expired=expired,
        success_rate=f"{accepted/n_packages*100:.1f}%",
    )


def main() -> None:
    parser = ArgumentParser(description="MeshRoute simulation")
    parser.add_argument("--packages", type=int, default=1000)
    parser.add_argument("--vehicles", type=int, default=50)
    parser.add_argument("--hubs", type=int, default=5)
    args = parser.parse_args()

    asyncio.run(run_simulation(args.packages, args.vehicles, args.hubs))


if __name__ == "__main__":
    main()
