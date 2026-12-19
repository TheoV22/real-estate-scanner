"""Port protocol for property persistence."""

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from backend.src.core.entities.property import PropertyEntity


@runtime_checkable
class PropertyRepositoryPort(Protocol):
    """Abstract boundary for property persistence and retrieval."""

    async def get_existing_ids(self) -> set[str]:
        """Retrieve set of existing external listing IDs for deduplication."""
        ...

    async def save_properties(self, properties: list[PropertyEntity]) -> int:
        """Persist new property entities and return count saved."""
        ...

    async def update_properties(self, properties: list[PropertyEntity]) -> int:
        """Update existing entities (matched by external_id) and return count updated."""
        ...

    async def list_properties(
        self,
        city: str | None = None,
        postal_codes: Sequence[str] | None = None,
        min_price: float | None = None,
        max_price: float | None = None,
        min_surface: float | None = None,
        deal_score: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[PropertyEntity]:
        """Query persisted properties with optional filtering."""
        ...

    async def get_by_id(self, property_id: str) -> PropertyEntity | None:
        """Fetch single property by unique internal ID."""
        ...
