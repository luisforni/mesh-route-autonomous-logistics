from fastapi import APIRouter, Depends, HTTPException, status

from meshroute.core.kafka_client import Topics, publish
from meshroute.core.redis_client import RedisStateStore, get_redis
from meshroute.graphs.negotiation_graph import negotiation_graph
from meshroute.graphs.routing_graph import routing_graph
from meshroute.models.package import Package, PackageCreate, PackageStatus

router = APIRouter(prefix="/packages", tags=["packages"])


async def get_store() -> RedisStateStore:
    redis = await get_redis()
    return RedisStateStore(redis, "package")


@router.post("/", response_model=Package, status_code=status.HTTP_201_CREATED)
async def create_package(
    payload: PackageCreate,
    store: RedisStateStore = Depends(get_store),
) -> Package:
    pkg = Package(**payload.model_dump())
    await store.set(pkg.id, pkg.model_dump(mode="json"))

    await publish(
        Topics.PACKAGE_CREATED,
        pkg.model_dump(mode="json"),
        key=pkg.id,
    )
    return pkg


@router.get("/{package_id}", response_model=dict)
async def get_package(
    package_id: str,
    store: RedisStateStore = Depends(get_store),
) -> dict:
    state = await store.get(package_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Package not found")
    return state


@router.post("/{package_id}/negotiate", response_model=dict)
async def run_negotiation(
    package_id: str,
    bids: list[dict],
    store: RedisStateStore = Depends(get_store),
) -> dict:
    pkg_state = await store.get(package_id)
    if pkg_state is None:
        raise HTTPException(status_code=404, detail="Package not found")

    initial_state = {
        "package": pkg_state,
        "negotiation": {},
        "bids": bids,
        "routing_factor": 1.0,
        "result": "pending",
        "retries": 0,
    }
    final = await negotiation_graph.ainvoke(initial_state)
    return final


@router.post("/{package_id}/route", response_model=dict)
async def compute_route(
    package_id: str,
    hubs: list[dict],
    vehicle_id: str | None = None,
    store: RedisStateStore = Depends(get_store),
) -> dict:
    pkg_state = await store.get(package_id)
    if pkg_state is None:
        raise HTTPException(status_code=404, detail="Package not found")

    initial = {
        "package_id": package_id,
        "origin": pkg_state["origin"],
        "destination": pkg_state["destination"],
        "available_hubs": hubs,
        "direct_vehicle_id": vehicle_id,
        "direct_distance_km": 0.0,
        "via_hub_id": None,
        "route_type": "unknown",
        "total_distance_km": 0.0,
    }
    result = await routing_graph.ainvoke(initial)
    return result
