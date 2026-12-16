"""Use case to coordinate scraping, deduplication, valuation, persistence, and alerts."""

import logging
from dataclasses import dataclass, replace

from backend.src.core.entities.property import PropertyEntity
from backend.src.core.entities.value_objects import normalize_postal_code
from backend.src.core.errors import ScrapingError
from backend.src.core.use_cases.evaluate_deal import EvaluateDealUseCase
from backend.src.ports.listing_source import ListingSourcePort
from backend.src.ports.notification import NotificationPort
from backend.src.ports.property_repository import PropertyRepositoryPort

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ScanFilter:
    """Search and scanning criteria.

    No location is implied by default: callers provide a city name, a set of postal
    codes, or both. A filter with several postal codes is expanded by the use case so
    each source is queried once per code.
    """

    city: str | None = None
    postal_codes: tuple[str, ...] = ()
    min_price: float | None = None
    max_price: float | None = None
    min_surface: float | None = None
    property_type: str | None = None
    limit: int = 50

    def __post_init__(self) -> None:
        """Normalize location inputs so callers cannot smuggle blank or repeated values."""
        if self.city is not None:
            object.__setattr__(self, "city", self.city.strip() or None)

        unique_codes: list[str] = []
        for code in self.postal_codes:
            cleaned = code.strip()
            if cleaned and cleaned not in unique_codes:
                unique_codes.append(cleaned)
        if tuple(unique_codes) != self.postal_codes:
            object.__setattr__(self, "postal_codes", tuple(unique_codes))

    def matches_postal_code(self, postal_code: str | None) -> bool:
        """Return whether a listing belongs to the requested postal-code scope.

        A filter without postal codes is unconstrained. When codes are supplied they
        are authoritative: portal-side filtering is best-effort, so the use case must
        never ingest listings from another city or postal code.
        """
        if not self.postal_codes:
            return True
        requested = {normalize_postal_code(code) for code in self.postal_codes}
        requested.discard("")
        return normalize_postal_code(postal_code) in requested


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
        fetched_listings = await self._fetch_all_sources(criteria)
        raw_listings = [
            prop for prop in fetched_listings if criteria.matches_postal_code(prop.postal_code)
        ]
        discarded = len(fetched_listings) - len(raw_listings)
        if discarded:
            logger.info(
                "Discarded %s listing(s) outside requested postal codes %s",
                discarded,
                criteria.postal_codes,
            )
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
        for target in self._location_targets(criteria):
            for source in self._sources:
                source_name = source.__class__.__name__
                try:
                    listings = await source.fetch_listings(target)
                except ScrapingError as exc:
                    logger.warning(
                        "Source %s failed for postal codes %s: %s",
                        source_name,
                        target.postal_codes,
                        exc,
                    )
                    continue
                all_listings.extend(listings)
        return all_listings

    @staticmethod
    def _location_targets(criteria: ScanFilter) -> list[ScanFilter]:
        """Expand multi-postal-code filters into one single-code filter per code.

        Sources accept a single location, so fanning out keeps the port contract simple
        while letting one scan cover several postal codes (e.g. Lille 59000 + 59800).
        """
        if not criteria.postal_codes:
            return [criteria]
        return [replace(criteria, postal_codes=(code,)) for code in criteria.postal_codes]

    async def _dispatch_alerts(self, properties: list[PropertyEntity]) -> None:
        if not self._notifier:
            return
        for prop in properties:
            if prop.valuation and prop.valuation.is_attractive:
                await self._notifier.send_deal_alert(prop)
