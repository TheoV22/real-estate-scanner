"""Pydantic schemas for API request and response boundaries."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from backend.src.core.entities.investment import InvestmentProfile
from backend.src.core.entities.property import PropertyEntity
from backend.src.core.entities.value_objects import (
    BuildingCondition,
    ContactType,
    EnergyGrade,
    GHGGrade,
    HeatingType,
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


class PriceHistoryResponseSchema(BaseModel):
    """One observed price point for a listing."""

    price: float
    date: datetime | None = None
    variation: str | None = None
    delta_amount: float | None = None
    delta_percentage: float | None = None


class InvestmentResponseSchema(BaseModel):
    """Structured investment enrichment block exposed to the dashboard."""

    detail_fetched_at: datetime | None = None
    detail_url: str | None = None
    reference: str | None = None
    mandate_reference: str | None = None
    is_exclusive: bool | None = None

    price_without_fees: float | None = None
    agency_fees: float | None = None
    agency_fee_percentage: float | None = None
    fees_charged_to: str | None = None
    notary_fees: float | None = None
    notary_fees_payer: str | None = None
    charges_monthly: float | None = None
    coprop_annual_charges: float | None = None
    coprop_charges_per_lot: float | None = None
    property_tax_annual: float | None = None
    price_reduced: bool | None = None
    price_history: list[PriceHistoryResponseSchema] = Field(default_factory=list)

    is_coprop: bool | None = None
    coprop_lots_count: int | None = None
    coprop_occupied_lots_count: int | None = None
    coprop_has_procedure: bool | None = None
    coprop_procedure_details: str | None = None
    coprop_syndic_name: str | None = None

    energy_grade: EnergyGrade = EnergyGrade.UNKNOWN
    energy_consumption: float | None = None
    ghg_grade: GHGGrade = GHGGrade.UNKNOWN
    ghg_emission: float | None = None
    dpe_date: str | None = None
    energy_cost_annual_min: float | None = None
    energy_cost_annual_max: float | None = None
    energy_cost_reference_year: int | None = None
    heating_type: HeatingType = HeatingType.UNKNOWN
    work_to_do: bool | None = None

    carrez_surface: float | None = None
    land_surface: float | None = None
    rooms: int | None = None
    bedrooms: int | None = None
    bathrooms: int | None = None
    shower_rooms: int | None = None
    toilets: int | None = None
    floor: int | None = None
    total_floors: int | None = None
    construction_year: int | None = None
    building_condition: BuildingCondition = BuildingCondition.UNKNOWN
    exposure: str | None = None
    has_elevator: bool | None = None
    has_balcony: bool | None = None
    balcony_surface: float | None = None
    has_terrace: bool | None = None
    terrace_surface: float | None = None
    has_garden: bool | None = None
    garden_surface: float | None = None
    has_parking: bool | None = None
    parking_places: int | None = None
    has_garage: bool | None = None
    has_cellar: bool | None = None
    is_furnished: bool | None = None
    has_pool: bool | None = None
    has_air_conditioning: bool | None = None
    is_duplex: bool | None = None
    is_studio: bool | None = None
    has_fiber: bool | None = None
    has_georisques_mention: bool | None = None

    latitude: float | None = None
    longitude: float | None = None
    neighborhood: str | None = None
    is_address_exact: bool | None = None

    agency_name: str | None = None
    agency_city: str | None = None
    seller_type: str | None = None
    has_contact_email: bool | None = None
    has_contact_phone: bool | None = None

    @classmethod
    def from_profile(cls, profile: InvestmentProfile) -> "InvestmentResponseSchema":
        data = profile.to_dict()
        data["price_history"] = [
            PriceHistoryResponseSchema(**entry) for entry in data.get("price_history", [])
        ]
        return cls(**data)


class PropertySummaryResponseSchema(BaseModel):
    """Slim property payload returned by list and scan endpoints."""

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
    energy_grade: EnergyGrade = EnergyGrade.UNKNOWN
    images: list[str] = Field(default_factory=list)
    created_at: datetime

    @classmethod
    def from_entity(cls, entity: PropertyEntity) -> "PropertySummaryResponseSchema":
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
            energy_grade=entity.energy_grade,
            images=entity.images,
            created_at=entity.created_at,
        )


class PropertyDetailResponseSchema(PropertySummaryResponseSchema):
    """Full property payload returned by the detail and enrichment endpoints."""

    department: str | None = None
    bathrooms: int | None = None
    floor: int | None = None
    has_elevator: bool | None = None
    charges_monthly: float | None = None
    annual_charges: float | None = None
    property_tax_annual: float | None = None
    contact_type: ContactType = ContactType.OTHER
    is_private_seller: bool = False
    energy_consumption: float | None = None
    ghg_grade: GHGGrade = GHGGrade.UNKNOWN
    ghg_emission: float | None = None
    is_thermal_sieve: bool = False
    description: str = ""
    features: list[str] = Field(default_factory=list)
    photos_count: int = 0
    latitude: float | None = None
    longitude: float | None = None
    is_ground_floor: bool = False
    is_top_floor: bool = False
    published_at: datetime | None = None
    investment: InvestmentResponseSchema = Field(default_factory=InvestmentResponseSchema)

    @classmethod
    def from_entity(cls, entity: PropertyEntity) -> "PropertyDetailResponseSchema":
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
            energy_grade=entity.energy_grade,
            images=entity.images,
            created_at=entity.created_at,
            department=entity.department,
            bathrooms=entity.bathrooms,
            floor=entity.floor,
            has_elevator=entity.has_elevator,
            charges_monthly=entity.charges_monthly,
            annual_charges=entity.annual_charges,
            property_tax_annual=entity.property_tax_annual,
            contact_type=entity.contact_type,
            is_private_seller=entity.is_private_seller,
            energy_consumption=entity.energy_consumption,
            ghg_grade=entity.ghg_grade,
            ghg_emission=entity.ghg_emission,
            is_thermal_sieve=entity.is_thermal_sieve,
            description=entity.description,
            features=entity.features,
            photos_count=entity.photos_count,
            latitude=entity.coordinates.latitude if entity.coordinates else None,
            longitude=entity.coordinates.longitude if entity.coordinates else None,
            is_ground_floor=entity.is_ground_floor,
            is_top_floor=entity.is_top_floor,
            published_at=entity.published_at,
            investment=InvestmentResponseSchema.from_profile(entity.investment),
        )


class ScanResponseSchema(BaseModel):
    """Summary results from a scan execution."""

    scanned_count: int
    new_count: int
    duplicate_count: int
    new_properties: list[PropertySummaryResponseSchema]
