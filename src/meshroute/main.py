import structlog
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from meshroute import __version__
from meshroute.api.routes import hubs, metrics, packages, vehicles
from meshroute.core.config import get_settings
from meshroute.core.kafka_client import close_producer
from meshroute.core.redis_client import close_redis

logger = structlog.get_logger(__name__)


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="MeshRoute API",
        description="Autonomous Reverse Logistics Mesh Network",
        version=__version__,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(packages.router, prefix="/api/v1")
    app.include_router(vehicles.router, prefix="/api/v1")
    app.include_router(hubs.router, prefix="/api/v1")
    app.include_router(metrics.router)

    @app.on_event("startup")
    async def on_startup() -> None:
        logger.info("meshroute_starting", version=__version__, env=settings.app_env)

    @app.on_event("shutdown")
    async def on_shutdown() -> None:
        await close_redis()
        await close_producer()
        logger.info("meshroute_stopped")

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok", "version": __version__}

    return app


app = create_app()


def run() -> None:
    settings = get_settings()
    uvicorn.run(
        "meshroute.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.app_env == "development",
        log_level=settings.app_log_level.lower(),
    )


if __name__ == "__main__":
    run()
