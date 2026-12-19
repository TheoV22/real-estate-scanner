import os
from pathlib import Path

import pytest

from backend.src.adapters.storage.excel_repository import ExcelPropertyRepository
from backend.src.core.entities.property import DealScore, PropertyEntity, ValuationEntity
from backend.src.core.entities.value_objects import EnergyGrade, Price, PropertyType, SurfaceArea


@pytest.fixture
def temp_excel_path(tmp_path: Path) -> Path:
    return tmp_path / "test_properties.xlsx"


@pytest.mark.asyncio
async def test_excel_repository_save_and_retrieve(temp_excel_path: Path):
    repo = ExcelPropertyRepository(file_path=temp_excel_path)

    # Initial state is empty
    existing_ids = await repo.get_existing_ids()
    assert existing_ids == set()

    prop1 = PropertyEntity(
        id="prop-test-1",
        source="bienici",
        external_id="bienici-111",
        title="Appartement T3 Paris 11",
        property_type=PropertyType.APARTMENT,
        price=Price(500000.0),
        surface=SurfaceArea(55.0),
        city="Paris",
        postal_code="75011",
        url="https://www.bienici.com/annonce/111",
        rooms=3,
        bedrooms=2,
        energy_grade=EnergyGrade.D,
        valuation=ValuationEntity(
            estimated_market_price_per_sqm=10000.0,
            estimated_gross_yield=4.2,
            deal_score=DealScore.FAIR,
            discount_percentage=9.09,
        ),
    )

    prop2 = PropertyEntity(
        id="prop-test-2",
        source="bienici",
        external_id="bienici-222",
        title="Maison de ville Lyon",
        property_type=PropertyType.HOUSE,
        price=Price(350000.0),
        surface=SurfaceArea(100.0),
        city="Lyon",
        postal_code="69007",
        url="https://www.bienici.com/annonce/222",
        rooms=5,
        bedrooms=3,
        energy_grade=EnergyGrade.C,
        valuation=ValuationEntity(
            estimated_market_price_per_sqm=4500.0,
            estimated_gross_yield=5.6,
            deal_score=DealScore.HIGH_YIELD,
            discount_percentage=22.22,
        ),
    )

    saved_count = await repo.save_properties([prop1, prop2])
    assert saved_count == 2
    assert os.path.exists(temp_excel_path)

    # Check existing IDs
    updated_ids = await repo.get_existing_ids()
    assert "bienici-111" in updated_ids
    assert "bienici-222" in updated_ids

    # Query all
    all_props = await repo.list_properties()
    assert len(all_props) == 2

    # Query with filter
    lyon_props = await repo.list_properties(city="Lyon")
    assert len(lyon_props) == 1
    assert lyon_props[0].city == "Lyon"
    assert lyon_props[0].valuation is not None
    assert lyon_props[0].valuation.deal_score == DealScore.HIGH_YIELD

    # Query by ID
    fetched = await repo.get_by_id("prop-test-1")
    assert fetched is not None
    assert fetched.external_id == "bienici-111"
    assert fetched.price.amount == 500000.0


def _location_property(external_id: str, city: str, postal_code: str) -> PropertyEntity:
    return PropertyEntity(
        id=f"id-{external_id}",
        source="bienici",
        external_id=external_id,
        title=f"Listing {external_id}",
        property_type=PropertyType.APARTMENT,
        price=Price(250000.0),
        surface=SurfaceArea(60.0),
        city=city,
        postal_code=postal_code,
        url=f"https://example.com/{external_id}",
    )


@pytest.mark.asyncio
async def test_list_properties_filters_by_postal_codes(temp_excel_path: Path):
    repo = ExcelPropertyRepository(file_path=temp_excel_path)
    await repo.save_properties(
        [
            _location_property("lille-59000", "Lille", "59000"),
            _location_property("lille-59800", "Lille", "59800"),
            _location_property("marquette", "Marquette-Lez-Lille", "59520"),
        ]
    )

    results = await repo.list_properties(postal_codes=["59000", "59800"])

    assert {p.external_id for p in results} == {"lille-59000", "lille-59800"}


@pytest.mark.asyncio
async def test_list_properties_city_filter_is_exact(temp_excel_path: Path):
    repo = ExcelPropertyRepository(file_path=temp_excel_path)
    await repo.save_properties(
        [
            _location_property("lille", "Lille", "59000"),
            _location_property("marquette", "Marquette-Lez-Lille", "59520"),
        ]
    )

    results = await repo.list_properties(city="lille")

    assert [p.external_id for p in results] == ["lille"]


@pytest.mark.asyncio
async def test_excel_repository_persists_investment_and_updates_existing_row(
    temp_excel_path: Path,
):
    from dataclasses import replace
    from datetime import UTC, datetime

    from backend.src.core.entities.investment import InvestmentProfile, PriceHistoryEntry
    from backend.src.core.entities.value_objects import HeatingType

    repo = ExcelPropertyRepository(file_path=temp_excel_path)
    prop = _location_property("detail-1", "Lille", "59000")
    investment = InvestmentProfile(
        detail_fetched_at=datetime(2026, 12, 18, 10, 0, tzinfo=UTC),
        reference="REF-42",
        is_coprop=True,
        coprop_lots_count=24,
        coprop_annual_charges=1200.0,
        charges_monthly=100.0,
        coprop_has_procedure=False,
        energy_grade=EnergyGrade.F,
        dpe_date="2026-12-01",
        heating_type=HeatingType.INDIVIDUAL_ELECTRIC,
        has_fiber=True,
        price_history=(PriceHistoryEntry(price=249000.0, variation="BAISSE"),),
    )
    enriched = replace(
        prop,
        investment=investment,
        description="Detail description",
        charges_monthly=100.0,
        is_coprop=True,
        coprop_lots_count=24,
    )

    assert await repo.save_properties([enriched]) == 1
    fetched = await repo.get_by_id("detail-1")
    assert fetched is not None
    assert fetched.investment.reference == "REF-42"
    assert fetched.investment.is_coprop is True
    assert fetched.investment.coprop_lots_count == 24
    assert fetched.investment.price_history[0].price == 249000.0
    assert fetched.description == "Detail description"

    updated = replace(
        enriched,
        investment=replace(investment, reference="REF-43", coprop_lots_count=30),
    )
    assert await repo.update_properties([updated]) == 1
    reloaded = await repo.list_properties()
    assert len(reloaded) == 1
    assert reloaded[0].investment.reference == "REF-43"
    assert reloaded[0].investment.coprop_lots_count == 30
