from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field
from python_ulid import ULID

from meshroute.models.geo import GeoPoint


class HubStatus(StrEnum):
    OPERATIONAL = "operational"
    CONGESTED = "congested"
    FULL = "full"
    OFFLINE = "offline"


class Hub(BaseModel):
    id: str = Field(default_factory=lambda: str(ULID()))
    name: str
    position: GeoPoint
    capacity_packages: int
    current_packages: int = 0
    base_storage_rate_eur_h: float = Field(..., description="Base hourly storage fee")
    dynamic_multiplier: float = 1.0
    status: HubStatus = HubStatus.OPERATIONAL
    supported_vehicle_types: list[str] = Field(default_factory=list)
    last_updated: datetime = Field(default_factory=datetime.utcnow)

    @property
    def congestion_ratio(self) -> float:
        if self.capacity_packages == 0:
            return 1.0
        return self.current_packages / self.capacity_packages

    @property
    def effective_rate_eur_h(self) -> float:
        return self.base_storage_rate_eur_h * self.dynamic_multiplier

    def update_dynamic_pricing(self) -> None:
        ratio = self.congestion_ratio
        if ratio < 0.5:
            self.dynamic_multiplier = 0.8
            self.status = HubStatus.OPERATIONAL
        elif ratio < 0.8:
            self.dynamic_multiplier = 1.0 + ratio
            self.status = HubStatus.OPERATIONAL
        elif ratio < 0.95:
            self.dynamic_multiplier = 2.5
            self.status = HubStatus.CONGESTED
        else:
            self.dynamic_multiplier = 5.0
            self.status = HubStatus.FULL


class HubCreate(BaseModel):
    name: str
    position: GeoPoint
    capacity_packages: int = Field(..., gt=0)
    base_storage_rate_eur_h: float = Field(..., gt=0)
    supported_vehicle_types: list[str] = Field(default_factory=list)
