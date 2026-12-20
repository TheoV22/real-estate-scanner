# ADR-0004 — Raw Portal Payload Capture and Slim Frontend API Contract

- **Status**: Accepted (partially superseded by ADR-0005 and ADR-0006)
- **Date**: 2026-12-16
- **Deciders**: Project owner, AI pair programmer
- **Related**: ADR-0002, ADR-0003, ADR-0005, `docs/api/rest-contract.md`,
  `docs/sources/README.md`, `docs/architecture/system-overview.md`

---

## Context

Phase 1 (ADR-0003) established three live sources but normalized each portal response straight
into `PropertyEntity`. Two problems followed:

1. **Portal data was discarded at the adapter boundary.** Fields not in the domain entity — or
   fields needed later (coprop details, energy, fees, metadata, unmappable rows such as notaires
   listings without a surface) — were lost. Adding a later field would require re-scraping portals
   that have captchas (ParuVendu) or crawl-delays (Notaires).
2. **The API exposed the full domain entity (~60 fields)** even though the React dashboard consumes
   only 18. `extra_attributes` was also never persisted by the Excel adapter, so it could not serve
   as the raw store.

At the time of this decision, ParuVendu detail pages were considered captcha-protected and not
fetched, so its raw capture was the complete structured extraction of each list card. ADR-0005
later adds a separate resumable detail-enrichment pass with structured detail storage (still no
raw HTML), and extends the response schema with an additive nested `investment` block while
keeping these 18 top-level fields unchanged.

## Decision

1. **Two-stage adapter contract in `ListingSourcePort`.**
   Replace `fetch_listings(scan_filter)` with:
   - `async def fetch_raw_listings(scan_filter: ScanFilter) -> list[RawListing]` — retrieve the
     complete portal record before normalization.
   - `def map_raw_listing(raw: RawListing) -> PropertyEntity | None` — project one record into the
     domain entity, or return `None` when it cannot satisfy the domain contract.

   `fetch_listings` may remain as a convenience wrapper over the two stages.

2. **`RawListing` is a core immutable entity.**
   `backend/src/core/entities/raw_listing.py` defines a frozen dataclass with `source`,
   `external_id`, `url`, `payload: dict[str, Any]`, `fetched_at`, and `schema_version`, validated
   by `InvalidRawListingError`. It uses only stdlib and adds no infrastructure imports to `core/`.
   `Any` is confined to the raw portal payload and narrowed by each adapter.

3. **Raw payloads are persisted before mapping in a dedicated JSONL store.**
   A new port `RawListingRepositoryPort` (`save_raw_listings`, `get_raw_listing`,
   `list_raw_listings`) is implemented by `JsonlRawListingRepository`, writing
   `data/raw/{source}.jsonl`. Files are append-only and reads collapse to the latest record per
   `(source, external_id)`, ignoring corrupt lines. `data/` is already git-ignored.
   Excel is not reused: its 32,767-character cell limit cannot hold raw payloads, and it is the
   normalized system of record.

4. **`ScanListingsUseCase` persists raw listings before mapping.**
   For each successful source fetch it saves the raw records (best-effort; an `OSError` is logged
   and does not abort the scan), then maps and filters them. On non-`OSError` raw-store failures
   the behavior remains fail-fast. Unmappable rows remain available for later enrichment.

5. **The use case, not adapters, owns the authoritative filter.**
   Add `ScanFilter.matches_listing(entity)` applying postal-code scope, price bounds, minimum
   surface, and property type. Adapters may pre-filter to limit traffic, but the use case applies
   this gate before persistence.

6. **The API returns only the frontend contract.**
   Slim `PropertyResponseSchema` to exactly 18 fields consumed by the dashboard:
   `id`, `source`, `external_id`, `title`, `property_type`, `price`, `surface`, `price_per_sqm`,
   `city`, `postal_code`, `url`, `rooms`, `bedrooms`, `description`, `energy_grade`, `images`,
   `valuation`, `created_at`. Both list and detail endpoints initially used the same schema
   (superseded by ADR-0006: slim list summary + full detail schema). Domain richness
   and raw payloads remain in the backend stores; fields are added to the API only together with
   frontend usage.

7. **Each source is documented.**
   `docs/sources/` holds one document per source covering endpoints, supported retrieval filters,
   raw payload structure, observed field inventory, mapped versus raw-only fields, and
   normalization notes.

## Alternatives Considered

| Alternative | Why rejected |
| :--- | :--- |
| Persist raw payloads in the existing Excel workbook | 32,767-char cell limit; mixes raw history with the normalized store |
| Store raws as Python objects in memory only | Lost on process restart; defeats later enrichment |
| Keep exposing the full `PropertyEntity` and let the frontend ignore fields | Leaks unstable/internal fields and couples API to domain refactors |
| Fetch ParuVendu detail pages to enrich raw records in the scan pass | Captcha/rate-limit risk; deferred enrichment can use stored card HTML/URLs (separate pass added in ADR-0005) |
| Let each adapter enforce its own final filtering | Duplicates rules and risks drift; use case gate is authoritative |

## Consequences

**Positive**
- No portal data is lost; future fields and coprop enrichment can be backfilled from the raw store.
- Unmappable rows (e.g. notaires listings without surface) are retained for inspection/reprocessing.
- API payloads are smaller, stable, and match the frontend contract exactly.
- Source documentation makes filter support and field coverage explicit per portal.

**Negative / trade-offs**
- Raw JSONL grows append-only; rotation/deduplication is deferred.
- Raw payloads contain arbitrary portal fields and must not be exposed directly by the API.
- Mappers become explicit per source and must stay aligned with raw schema versions.
- Raw-store failures (non-`OSError`) still abort the scan; only I/O errors are logged and skipped.

**Enforcement**
- `backend/tests/unit/test_architecture_boundary.py` (core stays stdlib-only)
- `backend/tests/unit/test_raw_listing_repository.py`
- `backend/tests/unit/test_scanner.py::test_scan_persists_raw_listings_even_when_normalization_fails`
- Adapter raw-loader tests in `test_bienici_adapter.py`, `test_paruvendu_adapter.py`,
  `test_notaires_adapter.py`
- `backend/tests/unit/test_api.py::test_property_response_matches_frontend_contract`

## Rollout / Migration

1. Deploy the port, raw store, adapters, and composition-root wiring together. Existing Excel data
   stays valid; raw files are created lazily under `data/raw/`.
2. Run a Lille scan and confirm `data/raw/{bienici,paruvendu,notaires}.jsonl` are populated and API
   responses contain exactly the 18 contract keys.
3. Frontend needs no change: `frontend/src/types/property.ts` already matches the 18 fields.

Rollback: restore `ListingSourcePort.fetch_listings` and the previous `PropertyResponseSchema`.
Raw JSONL files are inert and can be deleted; no normalized-store migration is required.

## References

- `backend/src/core/entities/raw_listing.py`
- `backend/src/ports/raw_listing_repository.py`
- `backend/src/adapters/storage/jsonl_raw_repository.py`
- `backend/src/core/use_cases/scan_listings.py`
- `backend/src/adapters/api/schemas.py`
- `docs/sources/README.md`
