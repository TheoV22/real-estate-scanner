"""Property and Valuation core domain entities."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum

from typing import Any

from backend.src.core.entities.value_objects import (
    BuildingCondition,
    ContactType,
    Coordinates,
    EnergyGrade,
    GHGGrade,
    HeatingType,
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
    """Core real estate property domain entity serving as standardized extraction contract."""

    # Primary identification & source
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

    # Layout & structural details
    rooms: int | None = None
    bedrooms: int | None = None
    bathrooms: int | None = None
    floor: int | None = None
    total_floors: int | None = None
    has_elevator: bool | None = None
    construction_year: int | None = None
    building_condition: BuildingCondition = BuildingCondition.UNKNOWN
    raw_property_type: str | None = None

    # Financial & charges features (essential for net yield & cashflow ML)
    charges_monthly: float | None = None
    property_tax_annual: float | None = None
    agency_fees_included: bool | None = None
    agency_fee_percentage: float | None = None
    estimated_rent_monthly: float | None = None
    contact_type: ContactType = ContactType.OTHER

    # Surfaces & exterior amenities
    land_surface: float | None = None
    balcony_terrace_surface: float | None = None
    has_balcony: bool | None = None
    has_terrace: bool | None = None
    has_garden: bool | None = None
    has_parking: bool | None = None
    parking_places: int | None = None
    has_cellar: bool | None = None
    is_furnished: bool | None = None

    # Energy performance diagnostics & climate (continuous numeric & categorical)
    energy_grade: EnergyGrade = EnergyGrade.UNKNOWN
    energy_consumption: float | None = None  # kWh/m²/year
    ghg_grade: GHGGrade = GHGGrade.UNKNOWN
    ghg_emission: float | None = None  # kg CO2/m²/year
    heating_type: HeatingType = HeatingType.UNKNOWN

    # Geo spatial features
    department: str | None = None
    district: int | None = None
    coordinates: Coordinates | None = None
    is_address_exact: bool = False

    # Investment Opportunity & ML signals
    has_renovation_potential: bool = False
    is_coprop: bool | None = None
    coprop_lots_count: int | None = None

    # Content & Media
    description: str = ""
    images: list[str] = field(default_factory=list)
    features: list[str] = field(default_factory=list)
    extra_attributes: dict[str, Any] = field(default_factory=dict)

    # Valuation & Temporal metadata
    valuation: ValuationEntity | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    scanned_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    @property
    def price_per_sqm(self) -> float:
        """Calculate price per square meter."""
        return round(self.price.amount / self.surface.square_meters, 2)

    @property
    def is_private_seller(self) -> bool:
        """Indicates if the listing is from a direct individual (0% agency commission)."""
        return self.contact_type == ContactType.PRIVATE

    @property
    def annual_charges(self) -> float | None:
        """Estimated total annual co-ownership charges."""
        if self.charges_monthly is None:
            return None
        return round(self.charges_monthly * 12.0, 2)
