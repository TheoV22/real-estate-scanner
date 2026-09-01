"""Use case to coordinate scraping, deduplication, valuation, persistence, and alerts."""

from dataclasses import dataclass

from backend.src.core.entities.property import PropertyEntity
from backend.src.core.use_cases.evaluate_deal import EvaluateDealUseCase
from backend.src.ports.listing_source import ListingSourcePort
from backend.src.ports.notification import NotificationPort
from backend.src.ports.property_repository import PropertyRepositoryPort


@dataclass(frozen=True)
class ScanFilter:
    """Search and scanning criteria."""

    city: str = "Paris"
    postal_code: str | None = None
    min_price: float | None = None
    max_price: float | None = None
    min_surface: float | None = None
    property_type: str | None = None
    limit: int = 50


@dataclass(frozen=True)
class ScanResult:
    """Summary metrics of a scan run."""

    scanned_count: int
    new_count: int
    duplicate_count: int
    high_yield_count: int
    new_properties: list[PropertyEntity]


class ScanListingsUseCase:
    """Coordinates scraping pipeline, deduplication, deal valuation, storage, and alerts."""

    def __init__(
        self,
        listing_sources: list[ListingSourcePort],
        repository: PropertyRepositoryPort,
        evaluator: EvaluateDealUseCase,
        notifier: NotificationPort | None = None,
    ) -> None:
        self._sources = listing_sources
        self._repo = repository
        self._evaluator = evaluator
        self._notifier = notifier

    async def execute(self, criteria: ScanFilter) -> ScanResult:
        raw_listings = await self._fetch_all_sources(criteria)
        existing_ids = await self._repo.get_existing_ids()

        new_items: list[PropertyEntity] = []
        duplicate_count = 0

        for prop in raw_listings:
            if prop.external_id in existing_ids:
                duplicate_count += 1
                continue
            evaluated_prop = self._evaluator.execute(prop)
            new_items.append(evaluated_prop)
            existing_ids.add(prop.external_id)

        if new_items:
            await self._repo.save_properties(new_items)
            await self._dispatch_alerts(new_items)

        high_yield_deals = [p for p in new_items if p.valuation and p.valuation.is_attractive]
        return ScanResult(
            scanned_count=len(raw_listings),
            new_count=len(new_items),
            duplicate_count=duplicate_count,
            high_yield_count=len(high_yield_deals),
            new_properties=new_items,
        )

    async def _fetch_all_sources(self, criteria: ScanFilter) -> list[PropertyEntity]:
        all_listings: list[PropertyEntity] = []
        for source in self._sources:
            listings = await source.fetch_listings(criteria)
            all_listings.extend(listings)
        return all_listings

    async def _dispatch_alerts(self, properties: list[PropertyEntity]) -> None:
        if not self._notifier:
            return
        for prop in properties:
            if prop.valuation and prop.valuation.is_attractive:
                await self._notifier.send_deal_alert(prop)
