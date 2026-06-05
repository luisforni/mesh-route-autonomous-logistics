from fastapi import APIRouter, Depends, HTTPException, status

from meshroute.core.kafka_client import Topics, publish
from meshroute.core.redis_client import RedisStateStore, get_redis
from meshroute.models.vehicle import Vehicle, VehicleCreate, VehiclePosition

router = APIRouter(prefix="/vehicles", tags=["vehicles"])


async def get_store() -> RedisStateStore:
    redis = await get_redis()
    return RedisStateStore(redis, "vehicle")


@router.post("/", response_model=Vehicle, status_code=status.HTTP_201_CREATED)
async def register_vehicle(
    payload: VehicleCreate,
    store: RedisStateStore = Depends(get_store),
) -> Vehicle:
    vehicle = Vehicle(**payload.model_dump())
    await store.set(vehicle.id, vehicle.model_dump(mode="json"))
    return vehicle


@router.get("/{vehicle_id}", response_model=dict)
async def get_vehicle(
    vehicle_id: str,
    store: RedisStateStore = Depends(get_store),
) -> dict:
    state = await store.get(vehicle_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    return state


@router.patch("/{vehicle_id}/position")
async def update_position(
    vehicle_id: str,
    pos: VehiclePosition,
    store: RedisStateStore = Depends(get_store),
) -> dict:
    state = await store.get(vehicle_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Vehicle not found")

    await store.update(vehicle_id, {"position": pos.position.model_dump()})
    await publish(
        Topics.VEHICLE_POSITION,
        {"vehicle_id": vehicle_id, "position": pos.position.model_dump()},
        key=vehicle_id,
    )
    return {"updated": True}
