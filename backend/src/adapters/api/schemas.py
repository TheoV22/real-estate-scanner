"""Pydantic schemas for API request and response boundaries."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from backend.src.core.entities.property import DealScore, PropertyEntity
from backend.src.core.entities.value_objects import (
    BuildingCondition,
    ContactType,
    EnergyGrade,
    GHGGrade,
    PropertyType,
)


class ScanRequestSchema(BaseModel):
    """Payload to trigger a portal scan."""

    city: str = Field(default="Paris", description="Target city in France")
    postal_code: str | None = Field(default=None, description="Optional postal code")
    min_price: float | None = Field(default=None, ge=0)
    max_price: float | None = Field(default=None, ge=0)
    min_surface: float | None = Field(default=None, ge=0)
    property_type: str | None = Field(default=None)
    limit: int = Field(default=30, ge=1, le=100)
    sources: list[str] | None = Field(
        default=None,
        description="Optional list of portal sources to scan ('bienici', 'pap', 'logic_immo', 'seloger')",
    )


class ValuationResponseSchema(BaseModel):
    """Valuation and deal evaluation response model."""

    estimated_market_price_per_sqm: float
    estimated_gross_yield: float
    deal_score: DealScore
    discount_percentage: float
    is_attractive: bool


class PropertyResponseSchema(BaseModel):
    """Standardized property listing representation returned to clients."""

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
    department: str | None = None
    district: int | None = None
    url: str
    rooms: int | None = None
    bedrooms: int | None = None
    bathrooms: int | None = None
    floor: int | None = None
    total_floors: int | None = None
    has_elevator: bool | None = None
    construction_year: int | None = None
    building_condition: BuildingCondition = BuildingCondition.UNKNOWN
    charges_monthly: float | None = None
    property_tax_annual: float | None = None
    contact_type: ContactType = ContactType.OTHER
    is_private_seller: bool = False
    has_balcony: bool | None = None
    has_terrace: bool | None = None
    has_garden: bool | None = None
    has_parking: bool | None = None
    has_cellar: bool | None = None
    is_furnished: bool | None = None
    energy_grade: EnergyGrade = EnergyGrade.UNKNOWN
    energy_consumption: float | None = None
    ghg_grade: GHGGrade = GHGGrade.UNKNOWN
    ghg_emission: float | None = None
    has_renovation_potential: bool = False
    description: str = ""
    images: list[str] = []
    features: list[str] = []
    extra_attributes: dict[str, Any] = {}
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
            department=entity.department,
            district=entity.district,
            url=entity.url,
            rooms=entity.rooms,
            bedrooms=entity.bedrooms,
            bathrooms=entity.bathrooms,
            floor=entity.floor,
            total_floors=entity.total_floors,
            has_elevator=entity.has_elevator,
            construction_year=entity.construction_year,
            building_condition=entity.building_condition,
            charges_monthly=entity.charges_monthly,
            property_tax_annual=entity.property_tax_annual,
            contact_type=entity.contact_type,
            is_private_seller=entity.is_private_seller,
            has_balcony=entity.has_balcony,
            has_terrace=entity.has_terrace,
            has_garden=entity.has_garden,
            has_parking=entity.has_parking,
            has_cellar=entity.has_cellar,
            is_furnished=entity.is_furnished,
            energy_grade=entity.energy_grade,
            energy_consumption=entity.energy_consumption,
            ghg_grade=entity.ghg_grade,
            ghg_emission=entity.ghg_emission,
            has_renovation_potential=entity.has_renovation_potential,
            description=entity.description,
            images=entity.images,
            features=entity.features,
            extra_attributes=entity.extra_attributes,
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
