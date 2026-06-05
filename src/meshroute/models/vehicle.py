from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field
from python_ulid import ULID

from meshroute.models.geo import GeoPoint, Route


class VehicleType(StrEnum):
    DRONE = "drone"
    BIKE = "bike"
    VAN = "van"
    TRUCK = "truck"


class VehicleStatus(StrEnum):
    IDLE = "idle"
    BIDDING = "bidding"
    LOADING = "loading"
    EN_ROUTE = "en_route"
    AT_HUB = "at_hub"
    OFFLINE = "offline"


class Vehicle(BaseModel):
    id: str = Field(default_factory=lambda: str(ULID()))
    type: VehicleType
    position: GeoPoint
    capacity_kg: float
    capacity_m3: float
    speed_kmh: float
    cost_per_km_eur: float
    status: VehicleStatus = VehicleStatus.IDLE
    current_load_kg: float = 0.0
    current_load_m3: float = 0.0
    assigned_packages: list[str] = Field(default_factory=list)
    current_route: Route | None = None
    last_seen: datetime = Field(default_factory=datetime.utcnow)

    @property
    def available_kg(self) -> float:
        return self.capacity_kg - self.current_load_kg

    @property
    def available_m3(self) -> float:
        return self.capacity_m3 - self.current_load_m3

    @property
    def utilization_pct(self) -> float:
        return max(
            self.current_load_kg / self.capacity_kg,
            self.current_load_m3 / self.capacity_m3,
        ) * 100

    def can_carry(self, weight_kg: float, volume_m3: float) -> bool:
        return self.available_kg >= weight_kg and self.available_m3 >= volume_m3


class VehicleCreate(BaseModel):
    type: VehicleType
    position: GeoPoint
    capacity_kg: float = Field(..., gt=0)
    capacity_m3: float = Field(..., gt=0)
    speed_kmh: float = Field(..., gt=0)
    cost_per_km_eur: float = Field(..., gt=0)


class VehiclePosition(BaseModel):
    vehicle_id: str
    position: GeoPoint
    timestamp: datetime = Field(default_factory=datetime.utcnow)
