from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field
from python_ulid import ULID

from meshroute.models.geo import GeoPoint


class PackageStatus(StrEnum):
    PENDING = "pending"
    BIDDING = "bidding"
    ASSIGNED = "assigned"
    IN_TRANSIT = "in_transit"
    AT_HUB = "at_hub"
    DELIVERED = "delivered"
    FAILED = "failed"


class PackagePriority(StrEnum):
    STANDARD = "standard"
    EXPRESS = "express"
    CRITICAL = "critical"


class Package(BaseModel):
    id: str = Field(default_factory=lambda: str(ULID()))
    origin: GeoPoint
    destination: GeoPoint
    weight_kg: float = Field(..., gt=0, le=1000)
    volume_m3: float = Field(..., gt=0)
    deadline: datetime
    priority: PackagePriority = PackagePriority.STANDARD
    budget_eur: float = Field(..., gt=0, description="Max spend this package will pay for transport")
    status: PackageStatus = PackageStatus.PENDING
    assigned_vehicle_id: str | None = None
    assigned_hub_ids: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    delivered_at: datetime | None = None
    actual_cost_eur: float = 0.0

    @property
    def time_budget_minutes(self) -> float:
        return (self.deadline - datetime.utcnow()).total_seconds() / 60

    @property
    def is_urgent(self) -> bool:
        return self.time_budget_minutes < 60 or self.priority == PackagePriority.CRITICAL


class PackageCreate(BaseModel):
    origin: GeoPoint
    destination: GeoPoint
    weight_kg: float = Field(..., gt=0)
    volume_m3: float = Field(..., gt=0)
    deadline: datetime
    priority: PackagePriority = PackagePriority.STANDARD
    budget_eur: float = Field(..., gt=0)


class PackageBid(BaseModel):
    package_id: str
    vehicle_id: str
    price_eur: float
    estimated_delivery: datetime
    route_distance_km: float
