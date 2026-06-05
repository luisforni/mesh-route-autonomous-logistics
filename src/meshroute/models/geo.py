from pydantic import BaseModel, Field


class GeoPoint(BaseModel):
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)

    def to_tuple(self) -> tuple[float, float]:
        return (self.lat, self.lon)


class Route(BaseModel):
    waypoints: list[GeoPoint]
    distance_km: float
    estimated_minutes: int
