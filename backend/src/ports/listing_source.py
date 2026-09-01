"""Port protocol for property listing sources (scrapers)."""

from typing import Protocol, runtime_checkable

from backend.src.core.entities.property import PropertyEntity


@runtime_checkable
class ListingSourcePort(Protocol):
    """Abstract boundary for scraping or ingesting listings from portals."""

    async def fetch_listings(self, scan_filter: object) -> list[PropertyEntity]:
        """Extract and return normalized property domain entities."""
        ...
