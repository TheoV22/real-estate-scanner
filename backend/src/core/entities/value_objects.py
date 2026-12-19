"""Domain value objects with strict invariants."""

from dataclasses import dataclass
from enum import StrEnum

from backend.src.core.errors import (
    InvalidCoordinatesError,
    InvalidPriceError,
    InvalidSurfaceError,
)


def normalize_postal_code(value: str | None) -> str:
    """Reduce a French postal code to its first five digits.

    Portals frequently return suffixed or decorated values (``"59000 Lille"``,
    ``"59000.0"``). Domain scoping always compares the canonical five digits.
    """
    digits = "".join(char for char in (value or "") if char.isdigit())
    return digits[:5]


class PropertyType(StrEnum):
    """Supported real estate property types."""

    APARTMENT = "apartment"
    HOUSE = "house"
    BUILDING = "building"
    LAND = "land"
    COMMERCIAL = "commercial"
    PARKING = "parking"
    OTHER = "other"

    @classmethod
    def from_string(cls, value: str | None) -> "PropertyType":
        if not value:
            return cls.OTHER
        norm = value.strip().lower()
        try:
            return cls(norm)
        except ValueError:
            pass
        if "app" in norm or "flat" in norm:
            return cls.APARTMENT
        if "maison" in norm or "house" in norm or "villa" in norm:
            return cls.HOUSE
        if "immeuble" in norm or "building" in norm:
            return cls.BUILDING
        if "terrain" in norm or "land" in norm:
            return cls.LAND
        if "parking" in norm or "garage" in norm or "box" in norm:
            return cls.PARKING
        if "commerc" in norm or "local" in norm or "bureau" in norm:
            return cls.COMMERCIAL
        return cls.OTHER


class EnergyGrade(StrEnum):
    """French DPE Energy Performance Diagnostic grades (A to G)."""

    A = "A"
    B = "B"
    C = "C"
    D = "D"
    E = "E"
    F = "F"
    G = "G"
    UNKNOWN = "UNKNOWN"

    @classmethod
    def from_string(cls, value: str | None) -> "EnergyGrade":
        if not value:
            return cls.UNKNOWN
        try:
            return cls(value.strip().upper())
        except ValueError:
            return cls.UNKNOWN


class GHGGrade(StrEnum):
    """French GES (Greenhouse Gas) emissions diagnostic grades (A to G)."""

    A = "A"
    B = "B"
    C = "C"
    D = "D"
    E = "E"
    F = "F"
    G = "G"
    UNKNOWN = "UNKNOWN"

    @classmethod
    def from_string(cls, value: str | None) -> "GHGGrade":
        if not value:
            return cls.UNKNOWN
        try:
            return cls(value.strip().upper())
        except ValueError:
            return cls.UNKNOWN


class BuildingCondition(StrEnum):
    """Building physical condition category."""

    NEW = "NEW"
    GOOD = "GOOD"
    TO_RENOVATE = "TO_RENOVATE"
    UNKNOWN = "UNKNOWN"

    @classmethod
    def from_string(cls, value: str | None) -> "BuildingCondition":
        if not value:
            return cls.UNKNOWN
        norm = value.strip().lower()
        if "neuf" in norm or "new" in norm or "récent" in norm:
            return cls.NEW
        if "rénov" in norm or "travaux" in norm or "renov" in norm:
            return cls.TO_RENOVATE
        if "bon" in norm or "good" in norm or "parfait" in norm:
            return cls.GOOD
        return cls.UNKNOWN


class ContactType(StrEnum):
    """Origin contact / seller category."""

    PRIVATE = "PRIVATE"
    AGENCY = "AGENCY"
    OTHER = "OTHER"

    @classmethod
    def from_string(cls, value: str | None) -> "ContactType":
        if not value:
            return cls.OTHER
        norm = value.strip().lower()
        if "particulier" in norm or "private" in norm or "pap" in norm:
            return cls.PRIVATE
        if "pro" in norm or "agency" in norm or "agence" in norm:
            return cls.AGENCY
        return cls.OTHER


class HeatingType(StrEnum):
    """Heating energy and installation type."""

    INDIVIDUAL_ELECTRIC = "INDIVIDUAL_ELECTRIC"
    INDIVIDUAL_GAS = "INDIVIDUAL_GAS"
    COLLECTIVE_GAS = "COLLECTIVE_GAS"
    COLLECTIVE_ELECTRIC = "COLLECTIVE_ELECTRIC"
    HEAT_PUMP = "HEAT_PUMP"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"

    @classmethod
    def from_string(cls, value: str | None) -> "HeatingType":
        if not value:
            return cls.UNKNOWN
        try:
            return cls(value.strip().upper())
        except ValueError:
            pass
        norm = value.strip().lower()
        if "pompe" in norm or "heat_pump" in norm:
            return cls.HEAT_PUMP
        if "collectif" in norm and "gaz" in norm:
            return cls.COLLECTIVE_GAS
        if "collectif" in norm:
            return cls.COLLECTIVE_ELECTRIC
        if "gaz" in norm:
            return cls.INDIVIDUAL_GAS
        if "electrique" in norm or "électrique" in norm:
            return cls.INDIVIDUAL_ELECTRIC
        return cls.OTHER


@dataclass(frozen=True)
class Price:
    """Immutable price value object in EUR."""

    amount: float

    def __post_init__(self) -> None:
        if self.amount <= 0:
            raise InvalidPriceError(f"Price must be strictly positive, got {self.amount}")

    def __str__(self) -> str:
        return f"{self.amount:,.0f} €"


@dataclass(frozen=True)
class SurfaceArea:
    """Immutable surface area value object in square meters."""

    square_meters: float

    def __post_init__(self) -> None:
        if self.square_meters <= 0:
            raise InvalidSurfaceError(
                f"Surface area must be strictly positive, got {self.square_meters}"
            )

    def __str__(self) -> str:
        return f"{self.square_meters:.1f} m²"


@dataclass(frozen=True)
class Coordinates:
    """Immutable geographic coordinates (WGS84)."""

    latitude: float
    longitude: float

    def __post_init__(self) -> None:
        if not (-90.0 <= self.latitude <= 90.0):
            raise InvalidCoordinatesError(f"Latitude out of bounds: {self.latitude}")
        if not (-180.0 <= self.longitude <= 180.0):
            raise InvalidCoordinatesError(f"Longitude out of bounds: {self.longitude}")
