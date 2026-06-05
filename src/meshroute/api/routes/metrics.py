from fastapi import APIRouter
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, generate_latest
from starlette.responses import Response

router = APIRouter(prefix="/metrics", tags=["observability"])

packages_created = Counter("meshroute_packages_created_total", "Total packages registered")
packages_delivered = Counter("meshroute_packages_delivered_total", "Total packages delivered")
negotiations_accepted = Counter("meshroute_negotiations_accepted_total", "Successful negotiations")
negotiations_expired = Counter("meshroute_negotiations_expired_total", "Expired negotiations")
active_vehicles = Gauge("meshroute_active_vehicles", "Currently active vehicles")
hub_congestion = Gauge("meshroute_hub_congestion_ratio", "Hub congestion ratio", ["hub_id"])


@router.get("/prometheus", include_in_schema=False)
async def prometheus_metrics() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@router.get("/summary")
async def summary() -> dict:
    return {
        "packages_created": packages_created._value.get(),
        "packages_delivered": packages_delivered._value.get(),
        "negotiations_accepted": negotiations_accepted._value.get(),
        "negotiations_expired": negotiations_expired._value.get(),
    }
