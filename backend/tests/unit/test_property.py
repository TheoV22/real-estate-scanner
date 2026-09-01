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
