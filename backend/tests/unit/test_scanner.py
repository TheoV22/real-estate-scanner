import pytest

from backend.src.core.entities.property import PropertyEntity
from backend.src.core.entities.value_objects import Price, PropertyType, SurfaceArea
from backend.src.core.use_cases.evaluate_deal import EvaluateDealUseCase
from backend.src.core.use_cases.scan_listings import ScanFilter, ScanListingsUseCase


class MockListingSourcePort:
    def __init__(self, listings: list[PropertyEntity]):
        self._listings = listings

    async def fetch_listings(self, scan_filter: ScanFilter) -> list[PropertyEntity]:
        return self._listings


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

    async def fetch_listings(self, scan_filter: ScanFilter) -> list[PropertyEntity]:
        self.received_filters.append(scan_filter)
        return []


def test_scan_filter_normalizes_and_deduplicates_location_inputs():
    criteria = ScanFilter(city="  Lille  ", postal_codes=(" 59000 ", "59000", "59800", ""))

    assert criteria.city == "Lille"
    assert criteria.postal_codes == ("59000", "59800")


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
