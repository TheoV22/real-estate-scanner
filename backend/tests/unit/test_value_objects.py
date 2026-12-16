import pytest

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
    assert PropertyType.from_string("maison") == PropertyType.HOUSE
    assert PropertyType.from_string("immeuble") == PropertyType.BUILDING
    assert PropertyType.from_string("terrain") == PropertyType.LAND
    assert PropertyType.from_string("parking") == PropertyType.PARKING
    assert PropertyType.from_string("commercial") == PropertyType.COMMERCIAL
    assert PropertyType.from_string("other") == PropertyType.OTHER
    assert PropertyType.from_string("apartment") == PropertyType.APARTMENT
    assert PropertyType.from_string("house") == PropertyType.HOUSE
    assert PropertyType.from_string("building") == PropertyType.BUILDING
    assert PropertyType.from_string(None) == PropertyType.OTHER


def test_ghg_grade():
    assert GHGGrade.from_string("a") == GHGGrade.A
    assert GHGGrade.from_string("G") == GHGGrade.G
    assert GHGGrade.from_string("INVALID") == GHGGrade.UNKNOWN
    assert GHGGrade.from_string(None) == GHGGrade.UNKNOWN


def test_building_condition():
    assert BuildingCondition.from_string("neuf") == BuildingCondition.NEW
    assert BuildingCondition.from_string("travaux à prévoir") == BuildingCondition.TO_RENOVATE
    assert BuildingCondition.from_string("bon état") == BuildingCondition.GOOD
    assert BuildingCondition.from_string(None) == BuildingCondition.UNKNOWN


def test_contact_type():
    assert ContactType.from_string("particulier") == ContactType.PRIVATE
    assert ContactType.from_string("agence") == ContactType.AGENCY
    assert ContactType.from_string(None) == ContactType.OTHER


def test_heating_type():
    assert HeatingType.from_string("pompe à chaleur") == HeatingType.HEAT_PUMP
    assert HeatingType.from_string("gaz collectif") == HeatingType.COLLECTIVE_GAS
    assert HeatingType.from_string("électrique") == HeatingType.INDIVIDUAL_ELECTRIC
    assert HeatingType.from_string(None) == HeatingType.UNKNOWN
