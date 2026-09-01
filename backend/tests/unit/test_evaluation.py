from backend.src.core.entities.property import DealScore, PropertyEntity
from backend.src.core.entities.value_objects import Price, PropertyType, SurfaceArea
from backend.src.core.use_cases.evaluate_deal import EvaluateDealUseCase


def test_evaluate_deal_high_yield_and_discount():
    evaluator = EvaluateDealUseCase(
        city_benchmark_prices={"paris": 10000.0, "lyon": 4500.0, "default": 3500.0},
        city_benchmark_rents_per_sqm={"paris": 32.0, "lyon": 16.5, "default": 12.0},
    )
    # Lyon property at 3600 EUR/m2 vs benchmark of 4500 EUR/m2 -> 20% discount
    # Rent = 16.5 * 50 = 825/mo -> 9900/yr -> 9900 / 180000 = 5.5% gross yield
    prop = PropertyEntity(
        id="prop-lyon-1",
        source="bienici",
        external_id="ext-lyon-1",
        title="Appartement T2 Lyon 3",
        property_type=PropertyType.APARTMENT,
        price=Price(180000.0),
        surface=SurfaceArea(50.0),
        city="Lyon",
        postal_code="69003",
        url="https://example.com/prop-1",
    )
    evaluated = evaluator.execute(prop)
    assert evaluated.valuation is not None
    assert evaluated.valuation.discount_percentage == 20.0
    assert evaluated.valuation.estimated_gross_yield == 5.5
    assert evaluated.valuation.deal_score in (DealScore.EXCELLENT, DealScore.HIGH_YIELD)


def test_evaluate_deal_overpriced():
    evaluator = EvaluateDealUseCase(
        city_benchmark_prices={"paris": 10000.0},
        city_benchmark_rents_per_sqm={"paris": 30.0},
    )
    # Paris property at 14000 EUR/m2 vs 10000 EUR/m2 -> overpriced (-40% discount)
    prop = PropertyEntity(
        id="prop-paris-overpriced",
        source="bienici",
        external_id="ext-paris-2",
        title="Studio luxe",
        property_type=PropertyType.APARTMENT,
        price=Price(280000.0),
        surface=SurfaceArea(20.0),
        city="Paris",
        postal_code="75001",
        url="https://example.com/prop-2",
    )
    evaluated = evaluator.execute(prop)
    assert evaluated.valuation is not None
    assert evaluated.valuation.discount_percentage < 0
    assert evaluated.valuation.deal_score == DealScore.OVERPRICED
