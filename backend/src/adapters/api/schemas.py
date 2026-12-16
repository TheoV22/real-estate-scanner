"""Pydantic schemas for API request and response boundaries."""

from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, Field, StringConstraints

from backend.src.core.entities.property import DealScore, PropertyEntity
from backend.src.core.entities.value_objects import (
    BuildingCondition,
    ContactType,
    EnergyGrade,
    GHGGrade,
    PropertyType,
)

PostalCodeStr = Annotated[str, StringConstraints(pattern=r"^\d{5}$")]


class ScanRequestSchema(BaseModel):
    """Payload to trigger a portal scan. Location is caller-provided, not implied."""

    city: str | None = Field(default=None, description="Target city in France")
    postal_codes: list[PostalCodeStr] | None = Field(
        default=None,
        description="Optional postal codes to scan (e.g. ['59000', '59800'])",
    )
    min_price: float | None = Field(default=None, ge=0)
    max_price: float | None = Field(default=None, ge=0)
    min_surface: float | None = Field(default=None, ge=0)
    property_type: str | None = Field(default=None)
    limit: int = Field(default=30, ge=1, le=100)
    sources: list[str] | None = Field(
        default=None,
        description=(
            "Optional list of portal sources to scan ('bienici', 'pap', 'logic_immo', 'seloger')"
        ),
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
    schema_version: str = "1.0.0"
    title: str
    property_type: PropertyType
    price: float
    surface: float
    price_per_sqm: float
    city: str
    postal_code: str
    department: str | None = None
    region: str | None = None
    district: int | None = None
    neighborhood: str | None = None
    insee_code: str | None = None
    url: str
    rooms: int | None = None
    bedrooms: int | None = None
    bathrooms: int | None = None
    toilets: int | None = None
    floor: int | None = None
    total_floors: int | None = None
    has_elevator: bool | None = None
    construction_year: int | None = None
    building_condition: BuildingCondition = BuildingCondition.UNKNOWN
    charges_monthly: float | None = None
    annual_charges: float | None = None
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
    is_thermal_sieve: bool = False
    is_coprop: bool | None = None
    coprop_lots_count: int | None = None
    coprop_occupied_lots_count: int | None = None
    coprop_annual_charges: float | None = None
    coprop_charges_per_lot: float | None = None
    coprop_has_procedure: bool | None = None
    has_renovation_potential: bool = False
    is_entire_building: bool = False
    is_subdividable: bool = False
    keywords_detected: list[str] = []
    description: str = ""
    images: list[str] = []
    photos_count: int = 0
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
            schema_version=entity.schema_version,
            title=entity.title,
            property_type=entity.property_type,
            price=entity.price.amount,
            surface=entity.surface.square_meters,
            price_per_sqm=entity.price_per_sqm,
            city=entity.city,
            postal_code=entity.postal_code,
            department=entity.department,
            region=entity.region,
            district=entity.district,
            neighborhood=entity.neighborhood,
            insee_code=entity.insee_code,
            url=entity.url,
            rooms=entity.rooms,
            bedrooms=entity.bedrooms,
            bathrooms=entity.bathrooms,
            toilets=entity.toilets,
            floor=entity.floor,
            total_floors=entity.total_floors,
            has_elevator=entity.has_elevator,
            construction_year=entity.construction_year,
            building_condition=entity.building_condition,
            charges_monthly=entity.charges_monthly,
            annual_charges=entity.annual_charges,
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
            is_thermal_sieve=entity.is_thermal_sieve,
            is_coprop=entity.is_coprop,
            coprop_lots_count=entity.coprop_lots_count,
            coprop_occupied_lots_count=entity.coprop_occupied_lots_count,
            coprop_annual_charges=entity.coprop_annual_charges,
            coprop_charges_per_lot=entity.coprop_charges_per_lot,
            coprop_has_procedure=entity.coprop_has_procedure,
            has_renovation_potential=entity.has_renovation_potential,
            is_entire_building=entity.is_entire_building,
            is_subdividable=entity.is_subdividable,
            keywords_detected=entity.keywords_detected,
            description=entity.description,
            images=entity.images,
            photos_count=entity.photos_count,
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
