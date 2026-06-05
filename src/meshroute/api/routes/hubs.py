from fastapi import APIRouter, Depends, HTTPException, status

from meshroute.core.redis_client import RedisStateStore, get_redis
from meshroute.models.hub import Hub, HubCreate

router = APIRouter(prefix="/hubs", tags=["hubs"])


async def get_store() -> RedisStateStore:
    redis = await get_redis()
    return RedisStateStore(redis, "hub")


@router.post("/", response_model=Hub, status_code=status.HTTP_201_CREATED)
async def create_hub(
    payload: HubCreate,
    store: RedisStateStore = Depends(get_store),
) -> Hub:
    hub = Hub(**payload.model_dump())
    await store.set(hub.id, hub.model_dump(mode="json"))
    return hub


@router.get("/{hub_id}", response_model=dict)
async def get_hub(
    hub_id: str,
    store: RedisStateStore = Depends(get_store),
) -> dict:
    state = await store.get(hub_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Hub not found")
    return state


@router.get("/", response_model=list[dict])
async def list_hubs(store: RedisStateStore = Depends(get_store)) -> list[dict]:
    # In production, use a secondary index; for now return from a known set
    return []
