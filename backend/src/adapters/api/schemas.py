"""Pydantic schemas for API request and response boundaries."""

from datetime import datetime

from pydantic import BaseModel, Field

from backend.src.core.entities.property import DealScore, PropertyEntity
from backend.src.core.entities.value_objects import EnergyGrade, PropertyType


class ScanRequestSchema(BaseModel):
    """Payload to trigger a portal scan."""

    city: str = Field(default="Paris", description="Target city in France")
    postal_code: str | None = Field(default=None, description="Optional postal code")
    min_price: float | None = Field(default=None, ge=0)
    max_price: float | None = Field(default=None, ge=0)
    min_surface: float | None = Field(default=None, ge=0)
    property_type: str | None = Field(default=None)
    limit: int = Field(default=30, ge=1, le=100)


class ValuationResponseSchema(BaseModel):
    """Valuation and deal evaluation response model."""

    estimated_market_price_per_sqm: float
    estimated_gross_yield: float
    deal_score: DealScore
    discount_percentage: float
    is_attractive: bool


class PropertyResponseSchema(BaseModel):
    """Property listing representation returned to clients."""

    id: str
    source: str
    external_id: str
    title: str
    property_type: PropertyType
    price: float
    surface: float
    price_per_sqm: float
    city: str
    postal_code: str
    url: str
    rooms: int | None = None
    bedrooms: int | None = None
    description: str = ""
    energy_grade: EnergyGrade = EnergyGrade.UNKNOWN
    images: list[str] = []
    valuation: ValuationResponseSchema | None = None
    created_at: datetime

    @classmethod
    def from_entity(cls, entity: PropertyEntity) -> "PropertyResponseSchema":
        val_dto = None
        if entity.valuation:
            val_dto = ValuationResponseSchema(
                estimated_market_price_per_sqm=entity.valuation.estimated_market_price_per_sqm,
                estimated_gross_yield=entity.valuation.estimated_gross_yield,
                deal_score=entity.valuation.deal_score,
                discount_percentage=entity.valuation.discount_percentage,
                is_attractive=entity.valuation.is_attractive,
            )
        return cls(
            id=entity.id,
            source=entity.source,
            external_id=entity.external_id,
            title=entity.title,
            property_type=entity.property_type,
            price=entity.price.amount,
            surface=entity.surface.square_meters,
            price_per_sqm=entity.price_per_sqm,
            city=entity.city,
            postal_code=entity.postal_code,
            url=entity.url,
            rooms=entity.rooms,
            bedrooms=entity.bedrooms,
            description=entity.description,
            energy_grade=entity.energy_grade,
            images=entity.images,
            valuation=val_dto,
            created_at=entity.created_at,
        )


class ScanResponseSchema(BaseModel):
    """Summary results from a scan execution."""

    scanned_count: int
    new_count: int
    duplicate_count: int
    high_yield_count: int
    new_properties: list[PropertyResponseSchema]
