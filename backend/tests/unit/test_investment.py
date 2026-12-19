from datetime import UTC, datetime

import pytest

from backend.src.core.entities.investment import InvestmentProfile, PriceHistoryEntry
from backend.src.core.entities.value_objects import (
    BuildingCondition,
    EnergyGrade,
    GHGGrade,
    HeatingType,
)
from backend.src.core.errors import InvalidPriceError


def test_investment_profile_round_trips_json_safe_and_tolerates_corrupt_fields():
    fetched_at = datetime(2026, 12, 19, 10, 0, tzinfo=UTC)
    profile = InvestmentProfile(
        detail_fetched_at=fetched_at,
        detail_url="https://example.com/ad/1",
        reference="REF-1",
        is_exclusive=True,
        charges_monthly=100.0,
        coprop_annual_charges=1200.0,
        is_coprop=True,
        coprop_lots_count=24,
        coprop_has_procedure=False,
        energy_grade=EnergyGrade.F,
        ghg_grade=GHGGrade.C,
        heating_type=HeatingType.INDIVIDUAL_ELECTRIC,
        building_condition=BuildingCondition.TO_RENOVATE,
        work_to_do=True,
        proximity=("metro", "shop"),
        price_history=(
            PriceHistoryEntry(
                price=249000.0,
                date=fetched_at,
                variation="BAISSE",
                delta_amount=-6000.0,
                delta_percentage=-2.35,
            ),
        ),
    )

    data = profile.to_dict()

    assert data["detail_fetched_at"] == fetched_at.isoformat()
    assert data["energy_grade"] == "F"
    assert data["ghg_grade"] == "C"
    assert data["heating_type"] == "INDIVIDUAL_ELECTRIC"
    assert data["building_condition"] == "TO_RENOVATE"
    assert data["proximity"] == ["metro", "shop"]
    assert InvestmentProfile.from_dict(data) == profile

    tolerant = InvestmentProfile.from_dict(
        {
            "charges_monthly": "not-a-number",
            "is_coprop": "oui",
            "coprop_lots_count": "24",
            "proximity": ["metro", 42, None, ""],
            "price_history": [
                {"price": -1},
                {"price": "invalid"},
                {"price": 200000, "variation": "BAISSE"},
            ],
        }
    )
    assert tolerant.charges_monthly is None
    assert tolerant.is_coprop is True
    assert tolerant.coprop_lots_count == 24
    assert tolerant.proximity == ("metro",)
    assert len(tolerant.price_history) == 1
    assert tolerant.price_history[0].price == 200000.0


def test_price_history_entry_rejects_non_positive_price():
    with pytest.raises(InvalidPriceError):
        PriceHistoryEntry(price=0)
    assert PriceHistoryEntry.from_dict({"price": 0}) is None
