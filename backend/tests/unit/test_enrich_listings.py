from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from backend.src.core.entities.investment import InvestmentProfile
from backend.src.core.entities.property import PropertyEntity
from backend.src.core.entities.raw_listing import RawListing
from backend.src.core.entities.value_objects import Price, PropertyType, SurfaceArea
from backend.src.core.errors import PortalBlockedError, ScrapingError
from backend.src.core.use_cases.enrich_listings import EnrichListingsUseCase
from backend.src.core.use_cases.scan_listings import ScanFilter


def _property(
    external_id: str,
    *,
    source: str = "fake",
    city: str = "Lille",
    postal_code: str = "59000",
    fetched_at: datetime | None = None,
) -> PropertyEntity:
    return PropertyEntity(
        id=f"{source}-{external_id}",
        source=source,
        external_id=external_id,
        title=f"Listing {external_id}",
        property_type=PropertyType.APARTMENT,
        price=Price(200000.0),
        surface=SurfaceArea(50.0),
        city=city,
        postal_code=postal_code,
        url=f"https://example.com/{external_id}",
        investment=InvestmentProfile(detail_fetched_at=fetched_at),
    )


def _raw(external_id: str, source: str = "fake") -> RawListing:
    return RawListing(
        source=source,
        external_id=external_id,
        url=f"https://example.com/{external_id}",
        payload={"id": external_id},
    )


class _FakePropertyRepo:
    def __init__(self, properties: list[PropertyEntity]) -> None:
        self._properties = {prop.external_id: prop for prop in properties}
        self.updated: list[PropertyEntity] = []

    async def get_existing_ids(self) -> set[str]:
        return set(self._properties)

    async def save_properties(self, properties: list[PropertyEntity]) -> int:
        for prop in properties:
            self._properties[prop.external_id] = prop
        return len(properties)

    async def update_properties(self, properties: list[PropertyEntity]) -> int:
        for prop in properties:
            self._properties[prop.external_id] = prop
            self.updated.append(prop)
        return len(properties)

    async def list_properties(self, **kwargs: Any) -> list[PropertyEntity]:
        limit = int(kwargs.get("limit", 100))
        return list(self._properties.values())[:limit]

    async def get_by_id(self, property_id: str) -> PropertyEntity | None:
        return self._properties.get(property_id)


class _FakeRawRepo:
    def __init__(self, listings: list[RawListing]) -> None:
        self._listings = {(listing.source, listing.external_id): listing for listing in listings}
        self.saved: list[RawListing] = []

    async def save_raw_listings(self, listings: list[RawListing]) -> int:
        for listing in listings:
            self._listings[(listing.source, listing.external_id)] = listing
            self.saved.append(listing)
        return len(listings)

    async def get_raw_listing(self, source: str, external_id: str) -> RawListing | None:
        return self._listings.get((source, external_id))

    async def list_raw_listings(self, source: str | None = None) -> list[RawListing]:
        return [
            listing
            for (item_source, _), listing in self._listings.items()
            if source is None or item_source == source
        ]


class _FakeDetailSource:
    def __init__(
        self,
        behaviors: dict[str, str] | None = None,
        *,
        source_name: str = "fake",
        delay: float = 3.0,
    ) -> None:
        self.source_name = source_name
        self.detail_delay_seconds = delay
        self.behaviors = behaviors or {}
        self.calls: list[str] = []

    async def fetch_detail(self, raw: RawListing) -> RawListing:
        self.calls.append(raw.external_id)
        behavior = self.behaviors.get(raw.external_id)
        if behavior == "blocked":
            raise PortalBlockedError("captcha")
        if behavior == "fail":
            raise ScrapingError("upstream 500")
        fetched_at = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)
        return raw.with_detail(
            {"external_id": raw.external_id, "energy_grade": "E"},
            fetched_at=fetched_at,
        )

    def apply_detail(self, raw: RawListing, entity: PropertyEntity) -> PropertyEntity:
        profile = replace(
            entity.investment,
            detail_fetched_at=raw.detail_fetched_at,
            reference=f"REF-{entity.external_id}",
        )
        return replace(entity, investment=profile)


@pytest.mark.asyncio
async def test_enrich_skips_fresh_and_out_of_scope_and_persists_detail():
    now = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)
    fresh = _property("fresh", fetched_at=now - timedelta(days=1))
    stale = _property("stale", fetched_at=now - timedelta(days=8))
    out_of_scope = _property("paris", postal_code="75001", city="Paris")
    other_source = _property("other", source="other")
    repo = _FakePropertyRepo([fresh, stale, out_of_scope, other_source])
    raw_repo = _FakeRawRepo([_raw("fresh"), _raw("stale"), _raw("paris"), _raw("other", "other")])
    source = _FakeDetailSource()

    result = await EnrichListingsUseCase([source], repo, raw_repo, now=lambda: now).execute(
        ScanFilter(postal_codes=("59000",))
    )

    assert result.enriched_count == 1
    assert result.skipped_fresh_count == 1
    assert result.failed_count == 0
    assert result.enriched_property_ids == ("fake-stale",)
    assert source.calls == ["stale"]
    updated = repo.updated[0]
    assert updated.investment.reference == "REF-stale"
    assert updated.investment.detail_fetched_at == datetime(2026, 12, 19, 12, 0, tzinfo=UTC)
    saved_raw = raw_repo.saved[0]
    assert saved_raw.detail_payload == {"external_id": "stale", "energy_grade": "E"}
    assert saved_raw.detail_fetched_at == datetime(2026, 12, 19, 12, 0, tzinfo=UTC)


@pytest.mark.asyncio
async def test_enrich_caps_batch_and_sleeps_between_actual_detail_requests():
    now = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)
    repo = _FakePropertyRepo([_property("a"), _property("b"), _property("c")])
    raw_repo = _FakeRawRepo([_raw("a"), _raw("b"), _raw("c")])
    source = _FakeDetailSource(delay=3.0)
    sleeps: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    result = await EnrichListingsUseCase(
        [source],
        repo,
        raw_repo,
        batch_limit=2,
        sleep=fake_sleep,
        now=lambda: now,
    ).execute()

    assert result.enriched_count == 2
    assert source.calls == ["a", "b"]
    assert sleeps == [3.0]
    assert len(repo.updated) == 2


@pytest.mark.asyncio
async def test_enrich_stops_source_on_portal_blocked_and_keeps_prior_results():
    now = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)
    repo = _FakePropertyRepo([_property("a"), _property("b"), _property("c")])
    raw_repo = _FakeRawRepo([_raw("a"), _raw("b"), _raw("c")])
    source = _FakeDetailSource({"b": "blocked"}, delay=0.0)

    result = await EnrichListingsUseCase([source], repo, raw_repo, now=lambda: now).execute()

    assert result.enriched_count == 1
    assert result.blocked_sources == ("fake",)
    assert source.calls == ["a", "b"]
    assert [prop.external_id for prop in repo.updated] == ["a"]


@pytest.mark.asyncio
async def test_enrich_counts_failures_and_missing_raw_then_continues():
    now = datetime(2026, 12, 19, 12, 0, tzinfo=UTC)
    repo = _FakePropertyRepo([_property("missing"), _property("fails"), _property("ok")])
    raw_repo = _FakeRawRepo([_raw("fails"), _raw("ok")])
    source = _FakeDetailSource({"fails": "fail"}, delay=0.0)

    result = await EnrichListingsUseCase(
        [source], repo, raw_repo, batch_limit=3, now=lambda: now
    ).execute()

    assert result.failed_count == 2
    assert result.enriched_count == 1
    assert result.enriched_property_ids == ("fake-ok",)
    assert source.calls == ["fails", "ok"]
    assert [prop.external_id for prop in repo.updated] == ["ok"]
