"""Domain value objects with strict invariants."""

from dataclasses import dataclass
from enum import StrEnum

from backend.src.core.errors import (
    InvalidCoordinatesError,
    InvalidPriceError,
    InvalidSurfaceError,
)


class PropertyType(StrEnum):
    """Supported real estate property types."""

    APARTMENT = "apartment"
    HOUSE = "house"
    BUILDING = "building"
    LAND = "land"
    OTHER = "other"

    @classmethod
    def from_string(cls, value: str | None) -> "PropertyType":
        if not value:
            return cls.OTHER
        norm = value.strip().lower()
        if "app" in norm or "flat" in norm:
            return cls.APARTMENT
        if "maison" in norm or "house" in norm or "villa" in norm:
            return cls.HOUSE
        if "immeuble" in norm or "building" in norm:
            return cls.BUILDING
        if "terrain" in norm or "land" in norm:
            return cls.LAND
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
