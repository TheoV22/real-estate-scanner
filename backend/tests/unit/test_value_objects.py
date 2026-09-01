import pytest

from backend.src.core.entities.value_objects import (
    Coordinates,
    EnergyGrade,
    Price,
    PropertyType,
    SurfaceArea,
)
from backend.src.core.errors import InvalidCoordinatesError, InvalidPriceError, InvalidSurfaceError


def test_price_valid():
    price = Price(250000.0)
    assert price.amount == 250000.0
    assert str(price) == "250,000 €"


def test_price_rejects_negative_or_zero():
    with pytest.raises(InvalidPriceError):
        Price(0.0)
    with pytest.raises(InvalidPriceError):
        Price(-1000.0)


def test_surface_area_valid():
    surface = SurfaceArea(65.5)
    assert surface.square_meters == 65.5
    assert str(surface) == "65.5 m²"


def test_surface_area_rejects_non_positive():
    with pytest.raises(InvalidSurfaceError):
        SurfaceArea(0.0)
    with pytest.raises(InvalidSurfaceError):
        SurfaceArea(-12.0)


def test_coordinates_valid():
    coords = Coordinates(latitude=48.8566, longitude=2.3522)
    assert coords.latitude == 48.8566
    assert coords.longitude == 2.3522


def test_coordinates_rejects_invalid_range():
    with pytest.raises(InvalidCoordinatesError):
        Coordinates(latitude=95.0, longitude=2.3522)
    with pytest.raises(InvalidCoordinatesError):
        Coordinates(latitude=48.8566, longitude=190.0)


def test_energy_grade():
    assert EnergyGrade.from_string("b") == EnergyGrade.B
    assert EnergyGrade.from_string("UNKNOWN") == EnergyGrade.UNKNOWN
    assert EnergyGrade.from_string(None) == EnergyGrade.UNKNOWN


def test_property_type():
    assert PropertyType.from_string("appartement") == PropertyType.APARTMENT
    assert PropertyType.from_string("house") == PropertyType.HOUSE
    assert PropertyType.from_string("other") == PropertyType.OTHER
