"""Resumable, polite detail-page enrichment for persisted in-scope properties."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from backend.src.core.entities.property import PropertyEntity
from backend.src.core.entities.raw_listing import RawListing
from backend.src.core.errors import PortalBlockedError, ScrapingError
from backend.src.core.use_cases.scan_listings import ScanFilter
from backend.src.ports.listing_detail_source import ListingDetailSourcePort
from backend.src.ports.property_repository import PropertyRepositoryPort
from backend.src.ports.raw_listing_repository import RawListingRepositoryPort

logger = logging.getLogger(__name__)

DEFAULT_DETAIL_TTL = timedelta(days=7)
DEFAULT_DETAIL_BATCH_LIMIT = 20
_ALL_PROPERTIES_LIMIT = 10_000


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _stamp_detail(enriched: PropertyEntity, raw: RawListing) -> PropertyEntity:
    investment = enriched.investment
    if investment.detail_fetched_at is None and raw.detail_fetched_at is not None:
        investment = replace(investment, detail_fetched_at=raw.detail_fetched_at)
    if investment.detail_url is None and raw.url:
        investment = replace(investment, detail_url=raw.url)
    if investment is enriched.investment:
        return enriched
    return replace(enriched, investment=investment)


async def _persist_enrichment(
    repository: PropertyRepositoryPort,
    raw_repository: RawListingRepositoryPort,
    enriched: PropertyEntity,
    raw: RawListing,
) -> None:
    try:
        await raw_repository.save_raw_listings([raw])
    except OSError as exc:
        logger.warning("Failed to persist raw detail payload: %s", exc)
    await repository.update_properties([enriched])


def _is_fresh(prop: PropertyEntity, now: datetime, ttl: timedelta) -> bool:
    fetched_at = prop.investment.detail_fetched_at
    if fetched_at is None:
        return False
    if fetched_at.tzinfo is None:
        fetched_at = fetched_at.replace(tzinfo=UTC)
    return now - fetched_at < ttl


@dataclass(frozen=True)
class EnrichmentResult:
    """Summary of one resumable detail-enrichment pass."""

    enriched_count: int
    skipped_fresh_count: int
    failed_count: int
    blocked_sources: tuple[str, ...]
    enriched_property_ids: tuple[str, ...]


class EnrichListingsUseCase:
    """Fetches detail pages in capped, paced batches and persists structured enrichment.

    Freshness (``detail_fetched_at`` within the TTL) makes each run resumable: already
    enriched listings are skipped, while failures count toward the per-source batch cap
    so a flaky portal is not hammered. A ``PortalBlockedError`` stops that source for
    the remainder of the run and keeps all already-persisted enrichment.
    """

    def __init__(
        self,
        detail_sources: list[ListingDetailSourcePort],
        repository: PropertyRepositoryPort,
        raw_repository: RawListingRepositoryPort,
        *,
        ttl: timedelta = DEFAULT_DETAIL_TTL,
        batch_limit: int = DEFAULT_DETAIL_BATCH_LIMIT,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        now: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._sources = detail_sources
        self._repo = repository
        self._raw_repo = raw_repository
        self._ttl = ttl
        self._batch_limit = max(1, batch_limit)
        self._sleep = sleep
        self._now = now

    async def execute(
        self,
        criteria: ScanFilter | None = None,
        *,
        batch_limit: int | None = None,
    ) -> EnrichmentResult:
        """Enrich up to ``batch_limit`` stale in-scope properties per source."""
        limit = max(1, batch_limit) if batch_limit is not None else self._batch_limit
        stored = await self._repo.list_properties(limit=_ALL_PROPERTIES_LIMIT)
        enriched_count = 0
        skipped_fresh = 0
        failed_count = 0
        blocked: list[str] = []
        enriched_ids: list[str] = []
        now = self._now()

        for adapter in self._sources:
            source_name = adapter.source_name
            candidates = [
                prop
                for prop in stored
                if prop.source == source_name and self._matches_scope(prop, criteria)
            ]
            attempts = 0
            detail_requests = 0
            for prop in candidates:
                if _is_fresh(prop, now, self._ttl):
                    skipped_fresh += 1
                    continue
                if attempts >= limit:
                    break
                raw = await self._raw_repo.get_raw_listing(source_name, prop.external_id)
                if raw is None:
                    logger.warning(
                        "No stored raw payload for %s/%s; skipping detail enrichment",
                        source_name,
                        prop.external_id,
                    )
                    failed_count += 1
                    attempts += 1
                    continue
                if detail_requests > 0 and adapter.detail_delay_seconds > 0:
                    await self._sleep(adapter.detail_delay_seconds)
                attempts += 1
                detail_requests += 1
                try:
                    raw_with_detail = await adapter.fetch_detail(raw)
                except PortalBlockedError as exc:
                    logger.warning("Detail enrichment blocked for source %s: %s", source_name, exc)
                    blocked.append(source_name)
                    break
                except ScrapingError as exc:
                    logger.warning(
                        "Detail enrichment failed for %s/%s: %s",
                        source_name,
                        prop.external_id,
                        exc,
                    )
                    failed_count += 1
                    continue

                enriched = adapter.apply_detail(raw_with_detail, prop)
                enriched = _stamp_detail(enriched, raw_with_detail)
                await _persist_enrichment(self._repo, self._raw_repo, enriched, raw_with_detail)
                enriched_count += 1
                enriched_ids.append(enriched.id)

        return EnrichmentResult(
            enriched_count=enriched_count,
            skipped_fresh_count=skipped_fresh,
            failed_count=failed_count,
            blocked_sources=tuple(blocked),
            enriched_property_ids=tuple(enriched_ids),
        )

    @staticmethod
    def _matches_scope(prop: PropertyEntity, criteria: ScanFilter | None) -> bool:
        if criteria is None:
            return True
        if not criteria.matches_postal_code(prop.postal_code):
            return False
        if criteria.city and not criteria.postal_codes:
            return prop.city.strip().casefold() == criteria.city.strip().casefold()
        return True


class EnrichPropertyStatus(StrEnum):
    """Outcome categories for a single on-demand property enrichment."""

    ENRICHED = "ENRICHED"
    ALREADY_FRESH = "ALREADY_FRESH"
    NOT_FOUND = "NOT_FOUND"
    NO_RAW_PAYLOAD = "NO_RAW_PAYLOAD"
    UNSUPPORTED_SOURCE = "UNSUPPORTED_SOURCE"
    SOURCE_BLOCKED = "SOURCE_BLOCKED"
    SCRAPING_FAILED = "SCRAPING_FAILED"


@dataclass(frozen=True)
class EnrichPropertyResult:
    """Result of enriching one persisted property from its portal detail page."""

    status: EnrichPropertyStatus
    property: PropertyEntity | None = None


class EnrichPropertyUseCase:
    """Fetches and merges one property's detail page on demand.

    Reuses the shared detail-source ports and raw payload store. Freshness follows
    the same TTL as the batch pass so a user cannot hammer a portal by repeated clicks.
    """

    def __init__(
        self,
        detail_sources: list[ListingDetailSourcePort],
        repository: PropertyRepositoryPort,
        raw_repository: RawListingRepositoryPort,
        *,
        ttl: timedelta = DEFAULT_DETAIL_TTL,
        now: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._sources = detail_sources
        self._repo = repository
        self._raw_repo = raw_repository
        self._ttl = ttl
        self._now = now

    async def execute(self, property_id: str) -> EnrichPropertyResult:
        """Enrich a single property identified by internal id or external id."""
        prop = await self._repo.get_by_id(property_id)
        if prop is None:
            return EnrichPropertyResult(EnrichPropertyStatus.NOT_FOUND)
        adapter = next((s for s in self._sources if s.source_name == prop.source), None)
        if adapter is None:
            return EnrichPropertyResult(EnrichPropertyStatus.UNSUPPORTED_SOURCE, prop)
        if _is_fresh(prop, self._now(), self._ttl):
            return EnrichPropertyResult(EnrichPropertyStatus.ALREADY_FRESH, prop)
        raw = await self._raw_repo.get_raw_listing(prop.source, prop.external_id)
        if raw is None:
            return EnrichPropertyResult(EnrichPropertyStatus.NO_RAW_PAYLOAD, prop)
        try:
            raw_with_detail = await adapter.fetch_detail(raw)
        except PortalBlockedError as exc:
            logger.warning("On-demand enrichment blocked for %s: %s", prop.source, exc)
            return EnrichPropertyResult(EnrichPropertyStatus.SOURCE_BLOCKED, prop)
        except ScrapingError as exc:
            logger.warning(
                "On-demand enrichment failed for %s/%s: %s",
                prop.source,
                prop.external_id,
                exc,
            )
            return EnrichPropertyResult(EnrichPropertyStatus.SCRAPING_FAILED, prop)

        enriched = adapter.apply_detail(raw_with_detail, prop)
        enriched = _stamp_detail(enriched, raw_with_detail)
        await _persist_enrichment(self._repo, self._raw_repo, enriched, raw_with_detail)
        return EnrichPropertyResult(EnrichPropertyStatus.ENRICHED, enriched)
