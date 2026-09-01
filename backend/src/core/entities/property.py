"""Property and Valuation core domain entities."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum

from backend.src.core.entities.value_objects import (
    Coordinates,
    EnergyGrade,
    Price,
    PropertyType,
    SurfaceArea,
)


class DealScore(StrEnum):
    """Deal attractiveness category based on discount and gross yield."""

    EXCELLENT = "EXCELLENT"
    HIGH_YIELD = "HIGH_YIELD"
    FAIR = "FAIR"
    OVERPRICED = "OVERPRICED"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class ValuationEntity:
    """Valuation analysis and deal metrics for a property."""

    estimated_market_price_per_sqm: float
    estimated_gross_yield: float
    deal_score: DealScore = DealScore.UNKNOWN
    discount_percentage: float = 0.0

    @property
    def is_attractive(self) -> bool:
        return self.deal_score in (DealScore.EXCELLENT, DealScore.HIGH_YIELD)


@dataclass(frozen=True)
class PropertyEntity:
    """Core real estate property domain entity."""

    id: str
    source: str
    external_id: str
    title: str
    property_type: PropertyType
    price: Price
    surface: SurfaceArea
    city: str
    postal_code: str
    url: str
    rooms: int | None = None
    bedrooms: int | None = None
    description: str = ""
    energy_grade: EnergyGrade = EnergyGrade.UNKNOWN
    coordinates: Coordinates | None = None
    images: list[str] = field(default_factory=list)
    valuation: ValuationEntity | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    @property
    def price_per_sqm(self) -> float:
        """Calculate price per square meter."""
        return round(self.price.amount / self.surface.square_meters, 2)
