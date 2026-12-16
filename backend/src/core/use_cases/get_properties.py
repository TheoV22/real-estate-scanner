"""Query and filter persisted properties."""

from collections.abc import Sequence

from backend.src.core.entities.property import PropertyEntity
from backend.src.ports.property_repository import PropertyRepositoryPort


class GetPropertiesUseCase:
    """Fetches and filters properties from the repository."""

    def __init__(self, repository: PropertyRepositoryPort) -> None:
        self._repo = repository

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
        """Retrieve properties matching filter parameters."""
        return await self._repo.list_properties(
            city=city,
            postal_codes=postal_codes,
            min_price=min_price,
            max_price=max_price,
            min_surface=min_surface,
            deal_score=deal_score,
            limit=limit,
            offset=offset,
        )

    async def get_by_id(self, property_id: str) -> PropertyEntity | None:
        """Retrieve a single property by ID."""
        return await self._repo.get_by_id(property_id)
