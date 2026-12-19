"""Resumable, polite detail-page enrichment for persisted in-scope properties."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta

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
                if self._is_fresh(prop, now):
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
                enriched = self._stamp_detail(enriched, raw_with_detail)
                await self._persist(enriched, raw_with_detail)
                enriched_count += 1
                enriched_ids.append(enriched.id)

        return EnrichmentResult(
            enriched_count=enriched_count,
            skipped_fresh_count=skipped_fresh,
            failed_count=failed_count,
            blocked_sources=tuple(blocked),
            enriched_property_ids=tuple(enriched_ids),
        )

    async def _persist(self, enriched: PropertyEntity, raw: RawListing) -> None:
        try:
            await self._raw_repo.save_raw_listings([raw])
        except OSError as exc:
            logger.warning("Failed to persist raw detail payload: %s", exc)
        await self._repo.update_properties([enriched])

    @staticmethod
    def _stamp_detail(enriched: PropertyEntity, raw: RawListing) -> PropertyEntity:
        investment = enriched.investment
        if investment.detail_fetched_at is None and raw.detail_fetched_at is not None:
            investment = replace(investment, detail_fetched_at=raw.detail_fetched_at)
        if investment.detail_url is None and raw.url:
            investment = replace(investment, detail_url=raw.url)
        if investment is enriched.investment:
            return enriched
        return replace(enriched, investment=investment)

    def _is_fresh(self, prop: PropertyEntity, now: datetime) -> bool:
        fetched_at = prop.investment.detail_fetched_at
        if fetched_at is None:
            return False
        if fetched_at.tzinfo is None:
            fetched_at = fetched_at.replace(tzinfo=UTC)
        return now - fetched_at < self._ttl

    @staticmethod
    def _matches_scope(prop: PropertyEntity, criteria: ScanFilter | None) -> bool:
        if criteria is None:
            return True
        if not criteria.matches_postal_code(prop.postal_code):
            return False
        if criteria.city and not criteria.postal_codes:
            return prop.city.strip().casefold() == criteria.city.strip().casefold()
        return True
