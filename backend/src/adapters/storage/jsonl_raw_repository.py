"""JSONL storage adapter for raw portal listings."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from backend.src.core.entities.raw_listing import RawListing
from backend.src.core.errors import InvalidRawListingError


class JsonlRawListingRepository:
    """Append-only JSONL store for complete portal payloads.

    Each source gets its own ``data/raw/{source}.jsonl`` file. Writes are append-only so
    the history is preserved; reads collapse to the most recent record per listing.
    """

    def __init__(self, base_path: str | Path = "data/raw") -> None:
        self._base_path = Path(base_path)

    async def save_raw_listings(self, listings: list[RawListing]) -> int:
        """Append raw listings grouped by source and return the number written."""
        if not listings:
            return 0
        self._base_path.mkdir(parents=True, exist_ok=True)
        grouped: dict[str, list[RawListing]] = {}
        for listing in listings:
            grouped.setdefault(listing.source, []).append(listing)

        saved = 0
        for source, source_listings in grouped.items():
            path = self._path_for(source)
            with path.open("a", encoding="utf-8") as handle:
                for listing in source_listings:
                    serialized = json.dumps(self._serialize(listing), ensure_ascii=False)
                    handle.write(f"{serialized}\n")
                    saved += 1
        return saved

    async def get_raw_listing(self, source: str, external_id: str) -> RawListing | None:
        """Return the latest stored record for a listing, if any."""
        latest: RawListing | None = None
        for listing in await self.list_raw_listings(source):
            if listing.external_id == external_id:
                latest = listing
        return latest

    async def list_raw_listings(self, source: str | None = None) -> list[RawListing]:
        """Return the latest record per listing, optionally scoped to one source."""
        if not self._base_path.exists():
            return []
        paths = [self._path_for(source)] if source else sorted(self._base_path.glob("*.jsonl"))
        latest: dict[tuple[str, str], RawListing] = {}
        for path in paths:
            if not path.exists():
                continue
            for listing in self._read_file(path):
                key = (listing.source, listing.external_id)
                latest[key] = self._merge_latest(latest.get(key), listing)
        return list(latest.values())

    @staticmethod
    def _merge_latest(previous: RawListing | None, incoming: RawListing) -> RawListing:
        """Keep the newest summary while preserving the newest fetched detail payload."""
        if previous is None:
            return incoming
        detail_payload = incoming.detail_payload
        detail_fetched_at = incoming.detail_fetched_at
        detail_schema_version = incoming.detail_schema_version
        keep_previous = detail_payload is None and previous.detail_payload is not None
        if (
            not keep_previous
            and previous.detail_payload is not None
            and previous.detail_fetched_at is not None
            and (
                incoming.detail_fetched_at is None
                or previous.detail_fetched_at > incoming.detail_fetched_at
            )
        ):
            keep_previous = True
        if keep_previous:
            detail_payload = previous.detail_payload
            detail_fetched_at = previous.detail_fetched_at
            detail_schema_version = previous.detail_schema_version
        return replace(
            incoming,
            detail_payload=detail_payload,
            detail_fetched_at=detail_fetched_at,
            detail_schema_version=detail_schema_version,
        )

    def _path_for(self, source: str) -> Path:
        safe_source = re.sub(r"[^a-zA-Z0-9_-]", "_", source.strip()) or "unknown"
        return self._base_path / f"{safe_source}.jsonl"

    def _read_file(self, path: Path) -> Iterator[RawListing]:
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                stripped = line.strip()
                if not stripped:
                    continue
                listing = self._deserialize(stripped)
                if listing is not None:
                    yield listing

    @staticmethod
    def _serialize(listing: RawListing) -> dict[str, Any]:
        return {
            "source": listing.source,
            "external_id": listing.external_id,
            "url": listing.url,
            "payload": listing.payload,
            "fetched_at": listing.fetched_at.isoformat(),
            "schema_version": listing.schema_version,
            "detail_payload": listing.detail_payload,
            "detail_fetched_at": (
                listing.detail_fetched_at.isoformat() if listing.detail_fetched_at else None
            ),
            "detail_schema_version": listing.detail_schema_version,
        }

    @staticmethod
    def _deserialize(line: str) -> RawListing | None:
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            return None
        if not isinstance(data, dict):
            return None

        source = data.get("source")
        external_id = data.get("external_id")
        payload = data.get("payload")
        if not isinstance(source, str) or not isinstance(external_id, str):
            return None
        if not isinstance(payload, dict):
            return None

        raw_url = data.get("url")
        raw_schema_version = data.get("schema_version")
        raw_detail_payload = data.get("detail_payload")
        raw_detail_schema_version = data.get("detail_schema_version")
        try:
            return RawListing(
                source=source,
                external_id=external_id,
                payload=payload,
                url=raw_url if isinstance(raw_url, str) else None,
                fetched_at=_parse_datetime(data.get("fetched_at")) or datetime.now(UTC),
                schema_version=(
                    raw_schema_version if isinstance(raw_schema_version, str) else "1.0.0"
                ),
                detail_payload=raw_detail_payload if isinstance(raw_detail_payload, dict) else None,
                detail_fetched_at=_parse_datetime(data.get("detail_fetched_at")),
                detail_schema_version=(
                    raw_detail_schema_version
                    if isinstance(raw_detail_schema_version, str)
                    else None
                ),
            )
        except InvalidRawListingError:
            return None


def _parse_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
