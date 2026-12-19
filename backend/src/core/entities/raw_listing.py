"""Raw portal listing payload captured before domain normalization."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any

from backend.src.core.errors import InvalidRawListingError


@dataclass(frozen=True)
class RawListing:
    """Complete source record returned by a portal, preserved for later enrichment.

    The payload is intentionally untyped: it is the portal's own structure, and every
    adapter owns the knowledge of how to map it into a ``PropertyEntity``. Persisting it
    before normalization keeps listings that cannot yet satisfy the domain contract.

    ``detail_payload`` is stored alongside (never inside) the summary payload so a later
    scan summary refresh cannot erase previously fetched detail data.
    """

    source: str
    external_id: str
    payload: dict[str, Any]
    url: str | None = None
    fetched_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    schema_version: str = "1.0.0"
    detail_payload: dict[str, Any] | None = None
    detail_fetched_at: datetime | None = None
    detail_schema_version: str | None = None

    def __post_init__(self) -> None:
        if not self.source.strip():
            raise InvalidRawListingError("RawListing.source must be non-empty")
        if not self.external_id.strip():
            raise InvalidRawListingError("RawListing.external_id must be non-empty")
        if not isinstance(self.payload, dict):
            raise InvalidRawListingError("RawListing.payload must be a dictionary")
        if self.detail_payload is not None and not isinstance(self.detail_payload, dict):
            raise InvalidRawListingError("RawListing.detail_payload must be a dictionary")

    def with_detail(
        self,
        detail_payload: dict[str, Any],
        fetched_at: datetime | None = None,
        schema_version: str | None = None,
    ) -> RawListing:
        """Return a copy carrying a structured detail payload and freshness timestamp."""
        return replace(
            self,
            detail_payload=detail_payload,
            detail_fetched_at=fetched_at or datetime.now(UTC),
            detail_schema_version=schema_version or "1.0.0",
        )
