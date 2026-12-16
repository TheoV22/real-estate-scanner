# ADR-0001 — Lille-Focused Frontend, Location-Agnostic Backend

- **Status**: Accepted (decision 4 superseded by ADR-0002)
- **Date**: 2026-12-13
- **Deciders**: Project owner, AI pair programmer
- **Related**: ADR-0002, `docs/api/rest-contract.md`, `docs/test-matrices/traceability-matrix.md`

---

## Context

The product is being narrowed to **Lille (postal codes 59000 and 59800)** for the current phase:
the dashboard must show Lille listings only, with no multi-city scaling yet. At the same time the
backend must not regress into a Lille-only service — it should accept arbitrary city/postal-code
criteria so the same API can later serve other markets.

Existing constraints discovered before the change:

- `ScanFilter` / `ScanRequestSchema` hard-coded `city="Lille"` and `postal_code="59000"`.
- The list endpoint had no postal-code filter, and its `city` filter was a **substring** match, so
  `city=Lille` also matched `Marquette-Lez-Lille`.
- Offline mock fallbacks in PAP / Logic-Immo / SeLoger emitted `city="Lille"` with **Lyon postal
  codes**, polluting persisted data.
- `data/properties.xlsx` carried a legacy 20-column header while `EXCEL_COLUMNS` defines 32
  columns, so newly appended rows were misread.

## Decision

1. **Backend is location-agnostic.** `ScanFilter.city` and `ScanRequestSchema.city` default to
   `None`; the single `postal_code: str` becomes `postal_codes: tuple[str, ...]` (API:
   `list[str]`). `ScanFilter.__post_init__` trims blanks and de-duplicates codes.
2. **Multi-code scans fan out.** `ScanListingsUseCase._location_targets` expands a multi-code
   filter into one single-code `ScanFilter` per code, so `ListingSourcePort` keeps a simple
   single-location contract and existing `external_id` deduplication merges the results.
3. **List filtering is explicit and global.** `GET /api/properties` accepts a repeatable
   `postal_codes` query parameter. `ExcelPropertyRepository._matches_filter` matches an exact,
   case-insensitive city and postal codes by 5-digit set membership.
4. ~~**Mock fallbacks echo the request.** A shared `resolve_fallback_location` helper in
   `adapters/scrapers/normalization.py` uses the requested city/postal code, with
   `FALLBACK_CITY`/`FALLBACK_POSTAL_CODE` only as a documented dev default.~~
   **Superseded by ADR-0002:** mock fallbacks were removed entirely; portal failures are logged
   and skipped, and fetched listings are strictly filtered by requested postal code.
5. **Frontend is Lille-only by configuration.** `frontend/src/config/location.ts` is the single
   source of truth (`city: "Lille"`, `postalCodes: ["59000", "59800"]`). The city filter UI was
   removed; every list/scan request always sends both postal codes. No postal-code toggle.
6. **Persistence is regenerated.** `data/properties.xlsx` is git-ignored and recreated with the
   current 32-column header on first use, eliminating the legacy-header misalignment.

## Alternatives Considered

| Alternative | Why rejected |
| :--- | :--- |
| Keep `postal_code` singular and run one scan per code from the client | Leaks orchestration into the frontend; two round-trips; partial-failure handling duplicated |
| Make the frontend multi-city with a city/postal selector | Explicitly out of scope for this phase ("no scaling possible yet") |
| Keep substring city matching and rely only on postal codes | Left `Marquette-Lez-Lille` false positives and ambiguous semantics |
| Migrate the legacy workbook in place | More code and risk than regenerating a git-ignored, derived file |
| Add `postal_codes` while keeping `postal_code` as an alias | No external consumers exist; two ways to express one filter |

## Consequences

**Positive**
- One backend serves any market; the Lille constraint is a 17-line frontend config module.
- Lille data is defined by postal codes, so neighbouring communes containing "Lille" are excluded.
- ~~Scans produce correctly located data even when portals are unreachable (mocks echo the request).~~
  Superseded by ADR-0002: unreachable portals are logged and skipped; no listings are fabricated.

**Negative / trade-offs**
- `POST /api/scan` and `GET /api/properties` have a breaking parameter rename (`postal_code` →
  `postal_codes`).
- Multi-code scans issue `codes × sources` requests.
- The dashboard shows an empty list until the first Lille scan, because the workbook is generated.
- `ScanListingsUseCase` gains one static expansion helper (fan-out logic lives in the use case,
  not the adapters).

**Enforcement**
- Architectural guard: `backend/tests/unit/test_architecture_boundary.py`
- Behavioral tests:
  - `backend/tests/unit/test_scanner.py::test_scan_expands_postal_codes_into_one_fetch_per_code`
  - `backend/tests/unit/test_scanner.py::test_scan_filter_normalizes_and_deduplicates_location_inputs`
  - `backend/tests/unit/test_excel_repository.py::test_list_properties_filters_by_postal_codes`
  - `backend/tests/unit/test_excel_repository.py::test_list_properties_city_filter_is_exact`
  - `backend/tests/unit/test_api.py::test_scan_lille_and_filter_properties_by_postal_codes`
  - `backend/tests/unit/test_api.py::test_scan_rejects_malformed_postal_code`
  - `backend/tests/unit/test_scanner.py::test_scan_discards_listings_outside_requested_postal_codes`
    (added by ADR-0002)
- Documentation updated: `docs/api/rest-contract.md`, `docs/architecture/system-overview.md`,
  `docs/test-matrices/traceability-matrix.md`.

## Rollout / Migration

1. Delete any local `data/properties.xlsx` (now git-ignored); the adapter recreates it with the
   current header.
2. Update clients to send `postal_codes` (list) instead of `postal_code`.
3. Run a Lille scan (`make run` or the dashboard "Launch Scan") to populate 59000 + 59800.

Rollback: restore the previous file from version control and revert the API parameter rename; no
external state or migrations are involved.

## References

- `frontend/src/config/location.ts`
- `backend/src/core/use_cases/scan_listings.py`
- `backend/src/adapters/storage/excel_repository.py`
- `backend/src/adapters/scrapers/normalization.py`
