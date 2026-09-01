from datetime import UTC, datetime

from backend.src.core.entities.property import DealScore, PropertyEntity, ValuationEntity
from backend.src.core.entities.value_objects import EnergyGrade, Price, PropertyType, SurfaceArea


def test_property_entity_computes_price_per_sqm():
    prop = PropertyEntity(
        id="prop-123",
        source="bienici",
        external_id="ext-456",
        title="Appartement lumineux 3 pièces",
        property_type=PropertyType.APARTMENT,
        price=Price(300000.0),
        surface=SurfaceArea(60.0),
        rooms=3,
        bedrooms=2,
        city="Lyon",
        postal_code="69003",
        url="https://www.bienici.com/annonce/ext-456",
        energy_grade=EnergyGrade.C,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    assert prop.price_per_sqm == 5000.0


def test_valuation_entity_evaluation():
    val = ValuationEntity(
        estimated_market_price_per_sqm=5500.0,
        estimated_gross_yield=5.2,
        deal_score=DealScore.HIGH_YIELD,
        discount_percentage=9.09,
    )
    assert val.deal_score == DealScore.HIGH_YIELD
    assert val.estimated_gross_yield == 5.2
    assert val.is_attractive is True


def test_property_entity_standardized_contract_fields():
    from backend.src.core.entities.value_objects import BuildingCondition, ContactType, GHGGrade

    prop = PropertyEntity(
        id="prop-ml-1",
        source="pap",
        external_id="pap-999",
        title="Appartement à rénover Paris 10",
        property_type=PropertyType.APARTMENT,
        price=Price(200000.0),
        surface=SurfaceArea(40.0),
        city="Paris",
        postal_code="75010",
        department="75",
        district=10,
        url="https://www.pap.fr/annonces/rpap-999",
        rooms=2,
        bedrooms=1,
        bathrooms=1,
        floor=2,
        has_elevator=False,
        charges_monthly=100.0,
        property_tax_annual=600.0,
        contact_type=ContactType.PRIVATE,
        building_condition=BuildingCondition.TO_RENOVATE,
        energy_grade=EnergyGrade.F,
        energy_consumption=350.0,
        ghg_grade=GHGGrade.E,
        ghg_emission=45.0,
        has_renovation_potential=True,
        features=["cellar", "renovation_potential"],
        extra_attributes={"raw_portal": "pap"},
    )

    assert prop.is_private_seller is True
    assert prop.annual_charges == 1200.0
    assert prop.has_renovation_potential is True
    assert prop.department == "75"
    assert prop.district == 10
    assert "renovation_potential" in prop.features
    assert prop.extra_attributes["raw_portal"] == "pap"

