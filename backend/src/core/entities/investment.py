"""Investment-relevant enrichment profile attached to a property entity."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from backend.src.core.entities.value_objects import (
    BuildingCondition,
    EnergyGrade,
    GHGGrade,
    HeatingType,
)
from backend.src.core.errors import InvalidPriceError


@dataclass(frozen=True)
class PriceHistoryEntry:
    """One observed asking-price point for a listing."""

    price: float
    date: datetime | None = None
    variation: str | None = None
    delta_amount: float | None = None
    delta_percentage: float | None = None

    def __post_init__(self) -> None:
        if self.price <= 0:
            raise InvalidPriceError(f"Price history entry must be positive, got {self.price}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "price": self.price,
            "date": self.date.isoformat() if self.date else None,
            "variation": self.variation,
            "delta_amount": self.delta_amount,
            "delta_percentage": self.delta_percentage,
        }

    @classmethod
    def from_dict(cls, data: Any) -> PriceHistoryEntry | None:
        if not isinstance(data, dict):
            return None
        price = _opt_float(data.get("price"))
        if price is None or price <= 0:
            return None
        return cls(
            price=price,
            date=_parse_datetime(data.get("date")),
            variation=_opt_str(data.get("variation")),
            delta_amount=_opt_float(data.get("delta_amount")),
            delta_percentage=_opt_float(data.get("delta_percentage")),
        )


@dataclass(frozen=True)
class InvestmentProfile:
    """Structured investment data collected from portal summaries and detail pages.

    Every field is optional: summary scans populate what the list payload exposes and the
    resumable detail enrichment pass fills the rest. Serialization is JSON-safe so the
    profile can be persisted alongside the normalized property without infrastructure
    imports in ``core``.
    """

    # Provenance & references
    detail_fetched_at: datetime | None = None
    detail_url: str | None = None
    reference: str | None = None
    mandate_reference: str | None = None
    is_exclusive: bool | None = None

    # Transaction costs, recurring costs & price history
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
    price_history: tuple[PriceHistoryEntry, ...] = ()

    # Co-ownership
    is_coprop: bool | None = None
    coprop_lots_count: int | None = None
    coprop_occupied_lots_count: int | None = None
    coprop_has_procedure: bool | None = None
    coprop_procedure_details: str | None = None
    coprop_syndic_name: str | None = None

    # Energy & diagnostics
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

    # Structure & amenities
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

    # Location & proximity
    latitude: float | None = None
    longitude: float | None = None
    neighborhood: str | None = None
    proximity: tuple[str, ...] = ()
    is_address_exact: bool | None = None

    # Seller / agency
    agency_name: str | None = None
    agency_city: str | None = None
    seller_type: str | None = None
    has_contact_email: bool | None = None
    has_contact_phone: bool | None = None

    def has_details(self) -> bool:
        """Return whether a detail-page pass has produced this profile."""
        return self.detail_fetched_at is not None

    def to_dict(self) -> dict[str, Any]:
        """Serialize the profile into JSON-safe primitives."""
        return {
            "detail_fetched_at": (
                self.detail_fetched_at.isoformat() if self.detail_fetched_at else None
            ),
            "detail_url": self.detail_url,
            "reference": self.reference,
            "mandate_reference": self.mandate_reference,
            "is_exclusive": self.is_exclusive,
            "price_without_fees": self.price_without_fees,
            "agency_fees": self.agency_fees,
            "agency_fee_percentage": self.agency_fee_percentage,
            "fees_charged_to": self.fees_charged_to,
            "notary_fees": self.notary_fees,
            "notary_fees_payer": self.notary_fees_payer,
            "charges_monthly": self.charges_monthly,
            "coprop_annual_charges": self.coprop_annual_charges,
            "coprop_charges_per_lot": self.coprop_charges_per_lot,
            "property_tax_annual": self.property_tax_annual,
            "price_reduced": self.price_reduced,
            "price_history": [entry.to_dict() for entry in self.price_history],
            "is_coprop": self.is_coprop,
            "coprop_lots_count": self.coprop_lots_count,
            "coprop_occupied_lots_count": self.coprop_occupied_lots_count,
            "coprop_has_procedure": self.coprop_has_procedure,
            "coprop_procedure_details": self.coprop_procedure_details,
            "coprop_syndic_name": self.coprop_syndic_name,
            "energy_grade": self.energy_grade.value,
            "energy_consumption": self.energy_consumption,
            "ghg_grade": self.ghg_grade.value,
            "ghg_emission": self.ghg_emission,
            "dpe_date": self.dpe_date,
            "energy_cost_annual_min": self.energy_cost_annual_min,
            "energy_cost_annual_max": self.energy_cost_annual_max,
            "energy_cost_reference_year": self.energy_cost_reference_year,
            "heating_type": self.heating_type.value,
            "work_to_do": self.work_to_do,
            "carrez_surface": self.carrez_surface,
            "land_surface": self.land_surface,
            "rooms": self.rooms,
            "bedrooms": self.bedrooms,
            "bathrooms": self.bathrooms,
            "shower_rooms": self.shower_rooms,
            "toilets": self.toilets,
            "floor": self.floor,
            "total_floors": self.total_floors,
            "construction_year": self.construction_year,
            "building_condition": self.building_condition.value,
            "exposure": self.exposure,
            "has_elevator": self.has_elevator,
            "has_balcony": self.has_balcony,
            "balcony_surface": self.balcony_surface,
            "has_terrace": self.has_terrace,
            "terrace_surface": self.terrace_surface,
            "has_garden": self.has_garden,
            "garden_surface": self.garden_surface,
            "has_parking": self.has_parking,
            "parking_places": self.parking_places,
            "has_garage": self.has_garage,
            "has_cellar": self.has_cellar,
            "is_furnished": self.is_furnished,
            "has_pool": self.has_pool,
            "has_air_conditioning": self.has_air_conditioning,
            "is_duplex": self.is_duplex,
            "is_studio": self.is_studio,
            "has_fiber": self.has_fiber,
            "has_georisques_mention": self.has_georisques_mention,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "neighborhood": self.neighborhood,
            "proximity": list(self.proximity),
            "is_address_exact": self.is_address_exact,
            "agency_name": self.agency_name,
            "agency_city": self.agency_city,
            "seller_type": self.seller_type,
            "has_contact_email": self.has_contact_email,
            "has_contact_phone": self.has_contact_phone,
        }

    @classmethod
    def from_dict(cls, data: Any) -> InvestmentProfile:
        """Rebuild a profile from persisted JSON, tolerating missing or corrupt values."""
        if not isinstance(data, dict):
            return cls()
        history = [
            entry
            for raw in data.get("price_history") or []
            if (entry := PriceHistoryEntry.from_dict(raw)) is not None
        ]
        proximity = tuple(
            item for item in (data.get("proximity") or []) if isinstance(item, str) and item
        )
        return cls(
            detail_fetched_at=_parse_datetime(data.get("detail_fetched_at")),
            detail_url=_opt_str(data.get("detail_url")),
            reference=_opt_str(data.get("reference")),
            mandate_reference=_opt_str(data.get("mandate_reference")),
            is_exclusive=_opt_bool(data.get("is_exclusive")),
            price_without_fees=_opt_float(data.get("price_without_fees")),
            agency_fees=_opt_float(data.get("agency_fees")),
            agency_fee_percentage=_opt_float(data.get("agency_fee_percentage")),
            fees_charged_to=_opt_str(data.get("fees_charged_to")),
            notary_fees=_opt_float(data.get("notary_fees")),
            notary_fees_payer=_opt_str(data.get("notary_fees_payer")),
            charges_monthly=_opt_float(data.get("charges_monthly")),
            coprop_annual_charges=_opt_float(data.get("coprop_annual_charges")),
            coprop_charges_per_lot=_opt_float(data.get("coprop_charges_per_lot")),
            property_tax_annual=_opt_float(data.get("property_tax_annual")),
            price_reduced=_opt_bool(data.get("price_reduced")),
            price_history=tuple(history),
            is_coprop=_opt_bool(data.get("is_coprop")),
            coprop_lots_count=_opt_int(data.get("coprop_lots_count")),
            coprop_occupied_lots_count=_opt_int(data.get("coprop_occupied_lots_count")),
            coprop_has_procedure=_opt_bool(data.get("coprop_has_procedure")),
            coprop_procedure_details=_opt_str(data.get("coprop_procedure_details")),
            coprop_syndic_name=_opt_str(data.get("coprop_syndic_name")),
            energy_grade=EnergyGrade.from_string(_opt_str(data.get("energy_grade"))),
            energy_consumption=_opt_float(data.get("energy_consumption")),
            ghg_grade=GHGGrade.from_string(_opt_str(data.get("ghg_grade"))),
            ghg_emission=_opt_float(data.get("ghg_emission")),
            dpe_date=_opt_str(data.get("dpe_date")),
            energy_cost_annual_min=_opt_float(data.get("energy_cost_annual_min")),
            energy_cost_annual_max=_opt_float(data.get("energy_cost_annual_max")),
            energy_cost_reference_year=_opt_int(data.get("energy_cost_reference_year")),
            heating_type=HeatingType.from_string(_opt_str(data.get("heating_type"))),
            work_to_do=_opt_bool(data.get("work_to_do")),
            carrez_surface=_opt_float(data.get("carrez_surface")),
            land_surface=_opt_float(data.get("land_surface")),
            rooms=_opt_int(data.get("rooms")),
            bedrooms=_opt_int(data.get("bedrooms")),
            bathrooms=_opt_int(data.get("bathrooms")),
            shower_rooms=_opt_int(data.get("shower_rooms")),
            toilets=_opt_int(data.get("toilets")),
            floor=_opt_int(data.get("floor")),
            total_floors=_opt_int(data.get("total_floors")),
            construction_year=_opt_int(data.get("construction_year")),
            building_condition=BuildingCondition.from_string(
                _opt_str(data.get("building_condition"))
            ),
            exposure=_opt_str(data.get("exposure")),
            has_elevator=_opt_bool(data.get("has_elevator")),
            has_balcony=_opt_bool(data.get("has_balcony")),
            balcony_surface=_opt_float(data.get("balcony_surface")),
            has_terrace=_opt_bool(data.get("has_terrace")),
            terrace_surface=_opt_float(data.get("terrace_surface")),
            has_garden=_opt_bool(data.get("has_garden")),
            garden_surface=_opt_float(data.get("garden_surface")),
            has_parking=_opt_bool(data.get("has_parking")),
            parking_places=_opt_int(data.get("parking_places")),
            has_garage=_opt_bool(data.get("has_garage")),
            has_cellar=_opt_bool(data.get("has_cellar")),
            is_furnished=_opt_bool(data.get("is_furnished")),
            has_pool=_opt_bool(data.get("has_pool")),
            has_air_conditioning=_opt_bool(data.get("has_air_conditioning")),
            is_duplex=_opt_bool(data.get("is_duplex")),
            is_studio=_opt_bool(data.get("is_studio")),
            has_fiber=_opt_bool(data.get("has_fiber")),
            has_georisques_mention=_opt_bool(data.get("has_georisques_mention")),
            latitude=_opt_float(data.get("latitude")),
            longitude=_opt_float(data.get("longitude")),
            neighborhood=_opt_str(data.get("neighborhood")),
            proximity=proximity,
            is_address_exact=_opt_bool(data.get("is_address_exact")),
            agency_name=_opt_str(data.get("agency_name")),
            agency_city=_opt_str(data.get("agency_city")),
            seller_type=_opt_str(data.get("seller_type")),
            has_contact_email=_opt_bool(data.get("has_contact_email")),
            has_contact_phone=_opt_bool(data.get("has_contact_phone")),
        )


def _opt_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _opt_float(value: Any) -> float | None:
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _opt_int(value: Any) -> int | None:
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _opt_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "oui", "yes", "1"}:
            return True
        if lowered in {"false", "non", "no", "0"}:
            return False
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    return None


def _parse_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
