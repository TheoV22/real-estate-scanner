"""Property and Valuation core domain entities."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from backend.src.core.entities.investment import InvestmentProfile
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
    toilets: int | None = None
    floor: int | None = None
    total_floors: int | None = None
    has_elevator: bool | None = None
    construction_year: int | None = None
    building_condition: BuildingCondition = BuildingCondition.UNKNOWN
    raw_property_type: str | None = None
    exposure: str | None = None

    # Financial & charges features (essential for net yield & cashflow ML)
    charges_monthly: float | None = None
    charges_per_lot: float | None = None
    property_tax_annual: float | None = None
    agency_fees_included: bool | None = None
    agency_fee_percentage: float | None = None
    estimated_rent_monthly: float | None = None
    estimated_gross_yield: float | None = None
    estimated_net_yield: float | None = None
    contact_type: ContactType = ContactType.OTHER

    # Surfaces & exterior amenities
    carrez_surface: float | None = None
    land_surface: float | None = None
    balcony_terrace_surface: float | None = None
    garden_surface: float | None = None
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
    region: str | None = None
    district: int | None = None
    neighborhood: str | None = None
    insee_code: str | None = None
    coordinates: Coordinates | None = None
    is_address_exact: bool = False

    # Co-propriété details (condominium investment risk & fee breakdown)
    is_coprop: bool | None = None
    coprop_lots_count: int | None = None
    coprop_occupied_lots_count: int | None = None
    coprop_annual_charges: float | None = None
    coprop_charges_per_lot: float | None = None
    coprop_has_procedure: bool | None = None

    # Investment Opportunity & ML signals
    has_renovation_potential: bool = False
    is_entire_building: bool = False
    is_subdividable: bool = False
    keywords_detected: list[str] = field(default_factory=list)

    # Content & Media
    description: str = ""
    images: list[str] = field(default_factory=list)
    features: list[str] = field(default_factory=list)
    extra_attributes: dict[str, Any] = field(default_factory=dict)

    # Investment enrichment collected from summary + detail pages
    investment: InvestmentProfile = field(default_factory=InvestmentProfile)

    # Valuation, Temporal metadata & Schema Version
    valuation: ValuationEntity | None = None
    schema_version: str = "1.0.0"
    published_at: datetime | None = None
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
        if self.charges_monthly is not None:
            return round(self.charges_monthly * 12.0, 2)
        if self.coprop_annual_charges is not None:
            return round(self.coprop_annual_charges, 2)
        return None

    @property
    def is_thermal_sieve(self) -> bool:
        """Indicates passoire thermique (DPE F or G, key discount & renovation driver)."""
        return self.energy_grade in (EnergyGrade.F, EnergyGrade.G)

    @property
    def is_ground_floor(self) -> bool:
        """True if the property is located on the ground floor (RDC)."""
        return self.floor == 0 if self.floor is not None else False

    @property
    def is_top_floor(self) -> bool:
        """True if the property is on the highest floor of the building."""
        if self.floor is None or self.total_floors is None:
            return False
        return self.floor == self.total_floors

    @property
    def photos_count(self) -> int:
        """Number of listing photographs."""
        return len(self.images)

    def _ml_numeric_features(self) -> dict[str, float | int | None]:
        return {
            "price": self.price.amount,
            "surface": self.surface.square_meters,
            "carrez_surface": self.carrez_surface,
            "land_surface": self.land_surface,
            "balcony_terrace_surface": self.balcony_terrace_surface,
            "garden_surface": self.garden_surface,
            "price_per_sqm": self.price_per_sqm,
            "rooms": self.rooms,
            "bedrooms": self.bedrooms,
            "bathrooms": self.bathrooms,
            "toilets": self.toilets,
            "floor": self.floor,
            "total_floors": self.total_floors,
            "construction_year": self.construction_year,
            "charges_monthly": self.charges_monthly,
            "annual_charges": self.annual_charges,
            "coprop_lots_count": self.coprop_lots_count,
            "coprop_charges_per_lot": self.coprop_charges_per_lot,
            "property_tax_annual": self.property_tax_annual,
            "estimated_rent_monthly": self.estimated_rent_monthly,
            "estimated_gross_yield": self.estimated_gross_yield,
            "energy_consumption": self.energy_consumption,
            "ghg_emission": self.ghg_emission,
            "parking_places": self.parking_places,
            "photos_count": self.photos_count,
            "latitude": self.coordinates.latitude if self.coordinates else None,
            "longitude": self.coordinates.longitude if self.coordinates else None,
        }

    def _ml_categorical_features(self) -> dict[str, str | None]:
        return {
            "source": self.source,
            "property_type": self.property_type.value,
            "energy_grade": self.energy_grade.value,
            "ghg_grade": self.ghg_grade.value,
            "building_condition": self.building_condition.value,
            "contact_type": self.contact_type.value,
            "heating_type": self.heating_type.value,
            "city": self.city,
            "postal_code": self.postal_code,
            "department": self.department,
            "region": self.region,
            "exposure": self.exposure,
        }

    def _ml_binary_flags(self) -> dict[str, bool | None]:
        return {
            "has_elevator": self.has_elevator,
            "has_balcony": self.has_balcony,
            "has_terrace": self.has_terrace,
            "has_garden": self.has_garden,
            "has_parking": self.has_parking,
            "has_cellar": self.has_cellar,
            "is_furnished": self.is_furnished,
            "is_private_seller": self.is_private_seller,
            "is_thermal_sieve": self.is_thermal_sieve,
            "has_renovation_potential": self.has_renovation_potential,
            "is_entire_building": self.is_entire_building,
            "is_subdividable": self.is_subdividable,
            "is_coprop": self.is_coprop,
            "coprop_has_procedure": self.coprop_has_procedure,
            "is_ground_floor": self.is_ground_floor,
            "is_top_floor": self.is_top_floor,
        }

    def to_ml_features(self) -> dict[str, Any]:
        """Flatten entity into tabular feature vector dictionary ready for ML models."""
        features: dict[str, Any] = {}
        features.update(self._ml_numeric_features())
        features.update(self._ml_categorical_features())
        features.update(self._ml_binary_flags())
        return features

    def _dict_identity_and_location(self) -> dict[str, Any]:
        coords_dict = (
            {"latitude": self.coordinates.latitude, "longitude": self.coordinates.longitude}
            if self.coordinates
            else None
        )
        return {
            "id": self.id,
            "source": self.source,
            "external_id": self.external_id,
            "schema_version": self.schema_version,
            "title": self.title,
            "url": self.url,
            "city": self.city,
            "postal_code": self.postal_code,
            "department": self.department,
            "region": self.region,
            "district": self.district,
            "neighborhood": self.neighborhood,
            "insee_code": self.insee_code,
            "coordinates": coords_dict,
        }

    def _dict_structure_and_financials(self) -> dict[str, Any]:
        return {
            "property_type": self.property_type.value,
            "price": self.price.amount,
            "surface": self.surface.square_meters,
            "price_per_sqm": self.price_per_sqm,
            "carrez_surface": self.carrez_surface,
            "land_surface": self.land_surface,
            "rooms": self.rooms,
            "bedrooms": self.bedrooms,
            "bathrooms": self.bathrooms,
            "toilets": self.toilets,
            "floor": self.floor,
            "total_floors": self.total_floors,
            "has_elevator": self.has_elevator,
            "construction_year": self.construction_year,
            "building_condition": self.building_condition.value,
            "charges_monthly": self.charges_monthly,
            "annual_charges": self.annual_charges,
            "property_tax_annual": self.property_tax_annual,
            "contact_type": self.contact_type.value,
            "is_private_seller": self.is_private_seller,
            "estimated_rent_monthly": self.estimated_rent_monthly,
            "estimated_gross_yield": self.estimated_gross_yield,
        }

    def _dict_amenities_energy_and_coprop(self) -> dict[str, Any]:
        return {
            "has_balcony": self.has_balcony,
            "has_terrace": self.has_terrace,
            "has_garden": self.has_garden,
            "has_parking": self.has_parking,
            "has_cellar": self.has_cellar,
            "is_furnished": self.is_furnished,
            "energy_grade": self.energy_grade.value,
            "energy_consumption": self.energy_consumption,
            "ghg_grade": self.ghg_grade.value,
            "ghg_emission": self.ghg_emission,
            "is_thermal_sieve": self.is_thermal_sieve,
            "is_coprop": self.is_coprop,
            "coprop_lots_count": self.coprop_lots_count,
            "coprop_occupied_lots_count": self.coprop_occupied_lots_count,
            "coprop_annual_charges": self.coprop_annual_charges,
            "coprop_charges_per_lot": self.coprop_charges_per_lot,
            "coprop_has_procedure": self.coprop_has_procedure,
        }

    def _dict_investment_and_media(self) -> dict[str, Any]:
        return {
            "has_renovation_potential": self.has_renovation_potential,
            "is_entire_building": self.is_entire_building,
            "is_subdividable": self.is_subdividable,
            "keywords_detected": self.keywords_detected,
            "features": self.features,
            "images": self.images,
            "photos_count": self.photos_count,
            "description": self.description,
            "extra_attributes": self.extra_attributes,
            "investment": self.investment.to_dict(),
            "published_at": self.published_at.isoformat() if self.published_at else None,
            "scanned_at": self.scanned_at.isoformat(),
            "created_at": self.created_at.isoformat(),
        }

    def to_dict(self) -> dict[str, Any]:
        """Convert standardized entity to serializable dictionary representation."""
        data: dict[str, Any] = {}
        data.update(self._dict_identity_and_location())
        data.update(self._dict_structure_and_financials())
        data.update(self._dict_amenities_energy_and_coprop())
        data.update(self._dict_investment_and_media())
        return data
