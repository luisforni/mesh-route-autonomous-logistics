from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field
from python_ulid import ULID


class NegotiationStatus(StrEnum):
    OPEN = "open"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    EXPIRED = "expired"


class Bid(BaseModel):
    id: str = Field(default_factory=lambda: str(ULID()))
    package_id: str
    vehicle_id: str
    price_eur: float
    estimated_delivery: datetime
    route_distance_km: float
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Negotiation(BaseModel):
    id: str = Field(default_factory=lambda: str(ULID()))
    package_id: str
    bids: list[Bid] = Field(default_factory=list)
    status: NegotiationStatus = NegotiationStatus.OPEN
    winning_bid_id: str | None = None
    opened_at: datetime = Field(default_factory=datetime.utcnow)
    closed_at: datetime | None = None
    ttl_seconds: int = 30

    @property
    def is_expired(self) -> bool:
        elapsed = (datetime.utcnow() - self.opened_at).total_seconds()
        return elapsed > self.ttl_seconds

    def best_bid(self) -> Bid | None:
        if not self.bids:
            return None
        return min(self.bids, key=lambda b: b.price_eur / max(b.confidence_score, 0.01))
