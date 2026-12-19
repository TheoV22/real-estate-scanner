"""Port protocol for raw portal listing persistence."""

from typing import Protocol, runtime_checkable

from backend.src.core.entities.raw_listing import RawListing


@runtime_checkable
class RawListingRepositoryPort(Protocol):
    """Abstract boundary for storing complete portal payloads before normalization."""

    async def save_raw_listings(self, listings: list[RawListing]) -> int:
        """Persist raw listings and return the number written."""
        ...

    async def get_raw_listing(self, source: str, external_id: str) -> RawListing | None:
        """Return the most recent raw record for a source listing, if present."""
        ...

    async def list_raw_listings(self, source: str | None = None) -> list[RawListing]:
        """Return the latest raw record per listing, optionally filtered by source."""
        ...
