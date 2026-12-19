import logging

import pytest

from backend.src.core.entities.property import PropertyEntity
from backend.src.core.entities.raw_listing import RawListing
from backend.src.core.entities.value_objects import Price, PropertyType, SurfaceArea
from backend.src.core.errors import ScrapingError
from backend.src.core.use_cases.evaluate_deal import EvaluateDealUseCase
from backend.src.core.use_cases.scan_listings import ScanFilter, ScanListingsUseCase


def _raw_listing(entity: PropertyEntity) -> RawListing:
    return RawListing(
        source=entity.source,
        external_id=entity.external_id,
        url=entity.url,
        payload={"entity": entity},
    )


def _map_raw_listing(raw: RawListing) -> PropertyEntity | None:
    entity = raw.payload.get("entity")
    return entity if isinstance(entity, PropertyEntity) else None


class MockListingSourcePort:
    def __init__(self, listings: list[PropertyEntity]):
        self._listings = listings

    async def fetch_raw_listings(self, scan_filter: ScanFilter) -> list[RawListing]:
        return [_raw_listing(listing) for listing in self._listings]

    def map_raw_listing(self, raw: RawListing) -> PropertyEntity | None:
        return _map_raw_listing(raw)


class MockPropertyRepositoryPort:
    def __init__(self, existing_ids: set[str] | None = None):
        self._existing_ids = existing_ids or set()
        self.saved_properties: list[PropertyEntity] = []

    async def get_existing_ids(self) -> set[str]:
        return self._existing_ids

    async def save_properties(self, properties: list[PropertyEntity]) -> int:
        self.saved_properties.extend(properties)
        for p in properties:
            self._existing_ids.add(p.external_id)
        return len(properties)


class MockNotificationPort:
    def __init__(self):
        self.alerts: list[PropertyEntity] = []

    async def send_deal_alert(self, property_deal: PropertyEntity) -> bool:
        self.alerts.append(property_deal)
        return True


class MockRawListingRepository:
    def __init__(self):
        self.saved: list[RawListing] = []

    async def save_raw_listings(self, listings: list[RawListing]) -> int:
        self.saved.extend(listings)
        return len(listings)

    async def get_raw_listing(self, source: str, external_id: str) -> RawListing | None:
        for listing in self.saved:
            if listing.source == source and listing.external_id == external_id:
                return listing
        return None

    async def list_raw_listings(self, source: str | None = None) -> list[RawListing]:
        if source is None:
            return list(self.saved)
        return [listing for listing in self.saved if listing.source == source]


class UnmappableListingSource:
    async def fetch_raw_listings(self, scan_filter: ScanFilter) -> list[RawListing]:
        return [RawListing(source="fake", external_id="unmappable", payload={"raw": True})]

    def map_raw_listing(self, raw: RawListing) -> PropertyEntity | None:
        return None


@pytest.mark.asyncio
async def test_scan_listings_deduplicates_and_saves_and_notifies():
    p1 = PropertyEntity(
        id="prop-1",
        source="bienici",
        external_id="ext-existing-1",
        title="Existing Property",
        property_type=PropertyType.APARTMENT,
        price=Price(200000.0),
        surface=SurfaceArea(50.0),
        city="Lyon",
        postal_code="69001",
        url="https://example.com/1",
    )
    p2 = PropertyEntity(
        id="prop-2",
        source="bienici",
        external_id="ext-new-2",
        title="High Yield Bargain",
        property_type=PropertyType.APARTMENT,
        price=Price(100000.0),
        surface=SurfaceArea(50.0),
        city="Lyon",
        postal_code="69002",
        url="https://example.com/2",
    )

    source = MockListingSourcePort([p1, p2])
    repo = MockPropertyRepositoryPort(existing_ids={"ext-existing-1"})
    notifier = MockNotificationPort()
    evaluator = EvaluateDealUseCase(
        city_benchmark_prices={"lyon": 4000.0},
        city_benchmark_rents_per_sqm={"lyon": 16.0},
    )

    scanner = ScanListingsUseCase(
        listing_sources=[source],
        repository=repo,
        evaluator=evaluator,
        notifier=notifier,
    )

    result = await scanner.execute(ScanFilter(city="Lyon", max_price=300000.0))

    assert result.scanned_count == 2
    assert result.new_count == 1
    assert result.duplicate_count == 1
    assert len(repo.saved_properties) == 1
    assert repo.saved_properties[0].external_id == "ext-new-2"
    assert len(notifier.alerts) >= 1


class RecordingListingSource:
    """Records the criteria each source call receives."""

    def __init__(self) -> None:
        self.received_filters: list[ScanFilter] = []

    async def fetch_raw_listings(self, scan_filter: ScanFilter) -> list[RawListing]:
        self.received_filters.append(scan_filter)
        return []

    def map_raw_listing(self, raw: RawListing) -> PropertyEntity | None:
        return None


def test_scan_filter_normalizes_and_deduplicates_location_inputs():
    criteria = ScanFilter(city="  Lille  ", postal_codes=(" 59000 ", "59000", "59800", ""))

    assert criteria.city == "Lille"
    assert criteria.postal_codes == ("59000", "59800")


@pytest.mark.asyncio
async def test_scan_persists_raw_listings_even_when_normalization_fails():
    raw_repo = MockRawListingRepository()
    scanner = ScanListingsUseCase(
        listing_sources=[UnmappableListingSource()],
        repository=MockPropertyRepositoryPort(),
        evaluator=EvaluateDealUseCase(),
        raw_repository=raw_repo,
    )

    result = await scanner.execute(ScanFilter(city="Lille"))

    assert result.scanned_count == 0
    assert [raw.external_id for raw in raw_repo.saved] == ["unmappable"]
    assert raw_repo.saved[0].payload == {"raw": True}


@pytest.mark.asyncio
async def test_scan_expands_postal_codes_into_one_fetch_per_code():
    source = RecordingListingSource()
    scanner = ScanListingsUseCase(
        listing_sources=[source],
        repository=MockPropertyRepositoryPort(),
        evaluator=EvaluateDealUseCase(),
    )

    await scanner.execute(ScanFilter(city="Lille", postal_codes=("59000", "59800")))

    assert [f.postal_codes for f in source.received_filters] == [("59000",), ("59800",)]
    assert all(f.city == "Lille" for f in source.received_filters)


@pytest.mark.asyncio
async def test_scan_without_postal_codes_fetches_once():
    source = RecordingListingSource()
    scanner = ScanListingsUseCase(
        listing_sources=[source],
        repository=MockPropertyRepositoryPort(),
        evaluator=EvaluateDealUseCase(),
    )

    await scanner.execute(ScanFilter(city="Lyon"))

    assert len(source.received_filters) == 1
    assert source.received_filters[0].postal_codes == ()


def _property(ext_id: str, city: str, postal_code: str) -> PropertyEntity:
    return PropertyEntity(
        id=f"prop-{ext_id}",
        source="fake",
        external_id=ext_id,
        title=f"Listing {city}",
        property_type=PropertyType.APARTMENT,
        price=Price(150000.0),
        surface=SurfaceArea(50.0),
        city=city,
        postal_code=postal_code,
        url=f"https://example.com/{ext_id}",
    )


@pytest.mark.asyncio
async def test_scan_discards_listings_outside_requested_postal_codes():
    source = MockListingSourcePort(
        [
            _property("lille-1", "Lille", "59000"),
            _property("paris-1", "Paris", "75001"),
        ]
    )
    repo = MockPropertyRepositoryPort()
    scanner = ScanListingsUseCase(
        listing_sources=[source],
        repository=repo,
        evaluator=EvaluateDealUseCase(),
    )

    result = await scanner.execute(ScanFilter(city="Lille", postal_codes=("59000",)))

    assert result.scanned_count == 1
    assert result.new_count == 1
    assert [p.postal_code for p in repo.saved_properties] == ["59000"]


def test_scan_filter_matches_listing_applies_price_surface_type_and_postal_scope():
    criteria = ScanFilter(
        postal_codes=("59000",),
        min_price=100000.0,
        max_price=300000.0,
        min_surface=40.0,
        property_type="house",
    )
    matching = PropertyEntity(
        id="prop-match",
        source="fake",
        external_id="match",
        title="Maison Lille",
        property_type=PropertyType.HOUSE,
        price=Price(200000.0),
        surface=SurfaceArea(80.0),
        city="Lille",
        postal_code="59000",
        url="https://example.com/match",
    )
    too_cheap = PropertyEntity(
        id="prop-cheap",
        source="fake",
        external_id="cheap",
        title="Maison Lille",
        property_type=PropertyType.HOUSE,
        price=Price(90000.0),
        surface=SurfaceArea(80.0),
        city="Lille",
        postal_code="59000",
        url="https://example.com/cheap",
    )
    too_small = PropertyEntity(
        id="prop-small",
        source="fake",
        external_id="small",
        title="Maison Lille",
        property_type=PropertyType.HOUSE,
        price=Price(200000.0),
        surface=SurfaceArea(30.0),
        city="Lille",
        postal_code="59000",
        url="https://example.com/small",
    )
    wrong_type = PropertyEntity(
        id="prop-flat",
        source="fake",
        external_id="flat",
        title="Appartement Lille",
        property_type=PropertyType.APARTMENT,
        price=Price(200000.0),
        surface=SurfaceArea(80.0),
        city="Lille",
        postal_code="59000",
        url="https://example.com/flat",
    )
    out_of_scope = PropertyEntity(
        id="prop-paris",
        source="fake",
        external_id="paris",
        title="Maison Paris",
        property_type=PropertyType.HOUSE,
        price=Price(200000.0),
        surface=SurfaceArea(80.0),
        city="Paris",
        postal_code="75001",
        url="https://example.com/paris",
    )

    assert criteria.matches_listing(matching) is True
    assert criteria.matches_listing(too_cheap) is False
    assert criteria.matches_listing(too_small) is False
    assert criteria.matches_listing(wrong_type) is False
    assert criteria.matches_listing(out_of_scope) is False


@pytest.mark.asyncio
async def test_scan_logs_and_keeps_partial_results_when_a_source_fails(caplog):
    failing = FailingListingSource()
    working = MockListingSourcePort([_property("lille-2", "Lille", "59800")])
    scanner = ScanListingsUseCase(
        listing_sources=[failing, working],
        repository=MockPropertyRepositoryPort(),
        evaluator=EvaluateDealUseCase(),
    )

    with caplog.at_level(logging.WARNING):
        result = await scanner.execute(ScanFilter(city="Lille", postal_codes=("59800",)))

    assert result.scanned_count == 1
    assert result.new_count == 1
    assert any("failed" in record.message.lower() for record in caplog.records)


@pytest.mark.asyncio
async def test_scan_returns_empty_result_when_all_sources_fail(caplog):
    scanner = ScanListingsUseCase(
        listing_sources=[FailingListingSource(), FailingListingSource()],
        repository=MockPropertyRepositoryPort(),
        evaluator=EvaluateDealUseCase(),
    )

    with caplog.at_level(logging.WARNING):
        result = await scanner.execute(ScanFilter(city="Lille", postal_codes=("59000",)))

    assert result.scanned_count == 0
    assert result.new_count == 0
    assert len([r for r in caplog.records if "failed" in r.message.lower()]) == 2


class FailingListingSource:
    async def fetch_raw_listings(self, scan_filter: ScanFilter) -> list[RawListing]:
        raise ScrapingError("portal unavailable")

    def map_raw_listing(self, raw: RawListing) -> PropertyEntity | None:
        return None
