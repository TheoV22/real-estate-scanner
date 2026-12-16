"""Port protocol for property listing sources (scrapers)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from backend.src.core.entities.property import PropertyEntity

if TYPE_CHECKING:
    from backend.src.core.use_cases.scan_listings import ScanFilter


@runtime_checkable
class ListingSourcePort(Protocol):
    """Abstract boundary for scraping or ingesting listings from portals."""

    async def fetch_listings(self, scan_filter: ScanFilter) -> list[PropertyEntity]:
        """Extract and return normalized property domain entities."""
        ...
