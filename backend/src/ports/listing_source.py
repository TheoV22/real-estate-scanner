"""Port protocol for property listing sources (scrapers)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from backend.src.core.entities.property import PropertyEntity
from backend.src.core.entities.raw_listing import RawListing

if TYPE_CHECKING:
    from backend.src.core.use_cases.scan_listings import ScanFilter


@runtime_checkable
class ListingSourcePort(Protocol):
    """Abstract boundary for scraping or ingesting listings from portals.

    Adapters expose two explicit stages:

    - ``fetch_raw_listings`` retrieves the complete portal record, before any
      normalization, so every source field can be preserved.
    - ``map_raw_listing`` projects that record into the domain ``PropertyEntity``.
    """

    async def fetch_raw_listings(self, scan_filter: ScanFilter) -> list[RawListing]:
        """Retrieve complete portal records for the requested scan criteria."""
        ...

    def map_raw_listing(self, raw: RawListing) -> PropertyEntity | None:
        """Normalize one raw portal record into a domain entity, if it is usable."""
        ...
