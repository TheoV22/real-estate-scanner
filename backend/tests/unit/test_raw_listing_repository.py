from datetime import UTC, datetime
from pathlib import Path

import pytest

from backend.src.adapters.storage.jsonl_raw_repository import JsonlRawListingRepository
from backend.src.core.entities.raw_listing import RawListing


def _raw(
    source: str,
    external_id: str,
    payload: dict[str, object],
    fetched_at: datetime | None = None,
) -> RawListing:
    return RawListing(
        source=source,
        external_id=external_id,
        url=f"https://example.com/{source}/{external_id}",
        payload=payload,
        fetched_at=fetched_at or datetime(2026, 12, 16, tzinfo=UTC),
    )


@pytest.mark.asyncio
async def test_jsonl_raw_repository_round_trips_complete_payload(tmp_path: Path):
    repository = JsonlRawListingRepository(tmp_path / "raw")
    listing = _raw(
        "bienici",
        "ad-1",
        {
            "id": "ad-1",
            "price": 249000,
            "nested": {"lots": 24, "procedure": False},
            "features": ["balcony", "cellar"],
        },
    )

    saved = await repository.save_raw_listings([listing])

    assert saved == 1
    stored = await repository.get_raw_listing("bienici", "ad-1")
    assert stored is not None
    assert stored.payload == listing.payload
    assert stored.url == listing.url
    assert stored.fetched_at == listing.fetched_at
    assert stored.schema_version == "1.0.0"


@pytest.mark.asyncio
async def test_jsonl_raw_repository_keeps_latest_record_per_listing(tmp_path: Path):
    repository = JsonlRawListingRepository(tmp_path / "raw")
    first = _raw("notaires", "2108094", {"row": {"prixAffiche": 205000}})
    second = _raw(
        "notaires",
        "2108094",
        {"row": {"prixAffiche": 199000}},
        fetched_at=datetime(2026, 12, 17, tzinfo=UTC),
    )

    await repository.save_raw_listings([first, second])

    stored = await repository.get_raw_listing("notaires", "2108094")
    assert stored is not None
    assert stored.payload == second.payload
    assert len(await repository.list_raw_listings("notaires")) == 1


@pytest.mark.asyncio
async def test_jsonl_raw_repository_filters_by_source_and_ignores_corrupt_lines(tmp_path: Path):
    base_path = tmp_path / "raw"
    repository = JsonlRawListingRepository(base_path)
    await repository.save_raw_listings(
        [
            _raw("bienici", "ad-1", {"id": "ad-1"}),
            _raw("paruvendu", "card-1", {"card_id": "card-1"}),
        ]
    )
    with (base_path / "bienici.jsonl").open("a", encoding="utf-8") as handle:
        handle.write("not-json\n")

    assert [item.external_id for item in await repository.list_raw_listings("bienici")] == ["ad-1"]
    assert [item.external_id for item in await repository.list_raw_listings("paruvendu")] == [
        "card-1"
    ]
    assert {item.source for item in await repository.list_raw_listings()} == {
        "bienici",
        "paruvendu",
    }


@pytest.mark.asyncio
async def test_jsonl_raw_repository_returns_none_for_unknown_listing(tmp_path: Path):
    repository = JsonlRawListingRepository(tmp_path / "raw")

    assert await repository.get_raw_listing("bienici", "missing") is None
    assert await repository.list_raw_listings() == []


@pytest.mark.asyncio
async def test_jsonl_raw_repository_round_trips_detail_and_preserves_it_on_summary_refresh(
    tmp_path: Path,
):
    repository = JsonlRawListingRepository(tmp_path / "raw")
    summary = _raw("bienici", "ad-detail", {"id": "ad-detail", "price": 250000})
    detail_time = datetime(2026, 12, 18, 9, 30, tzinfo=UTC)
    detailed = summary.with_detail(
        {"id": "ad-detail", "annualCondominiumFees": 720},
        fetched_at=detail_time,
    )

    await repository.save_raw_listings([summary, detailed])

    stored = await repository.get_raw_listing("bienici", "ad-detail")
    assert stored is not None
    assert stored.detail_payload == {"id": "ad-detail", "annualCondominiumFees": 720}
    assert stored.detail_fetched_at == detail_time
    assert stored.detail_schema_version == "1.0.0"

    refreshed_summary = _raw(
        "bienici",
        "ad-detail",
        {"id": "ad-detail", "price": 239000},
        fetched_at=datetime(2026, 12, 19, 8, 0, tzinfo=UTC),
    )
    await repository.save_raw_listings([refreshed_summary])

    merged = await repository.get_raw_listing("bienici", "ad-detail")
    assert merged is not None
    assert merged.payload == {"id": "ad-detail", "price": 239000}
    assert merged.detail_payload == {"id": "ad-detail", "annualCondominiumFees": 720}
    assert merged.detail_fetched_at == detail_time
