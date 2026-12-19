"""Port protocol for detail-page enrichment sources."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from backend.src.core.entities.property import PropertyEntity
from backend.src.core.entities.raw_listing import RawListing


@runtime_checkable
class ListingDetailSourcePort(Protocol):
    """Abstract boundary for resumable portal detail enrichment.

    Adapters expose their portal identifier and the minimum delay between detail
    requests so the use case can enforce polite per-source pacing. ``fetch_detail``
    performs exactly one portal request; pacing, batching and TTL live in the use case.
    """

    source_name: str
    detail_delay_seconds: float

    async def fetch_detail(self, raw: RawListing) -> RawListing:
        """Fetch and structure detail data for one summary listing.

        Returns a copy of ``raw`` carrying ``detail_payload`` and ``detail_fetched_at``.
        Raises ``PortalBlockedError`` on captcha/throttling and ``ScrapingError`` on
        other upstream failures.
        """
        ...

    def apply_detail(self, raw: RawListing, entity: PropertyEntity) -> PropertyEntity:
        """Merge a stored structured detail payload into an existing property entity."""
        ...
