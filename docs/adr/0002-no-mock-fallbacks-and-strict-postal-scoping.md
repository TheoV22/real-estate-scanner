# ADR-0002 — No Mock Fallbacks and Strict Postal-Code Scoping

- **Status**: Accepted
- **Date**: 2026-12-15
- **Deciders**: Project owner, AI pair programmer
- **Related**: ADR-0001, `docs/api/rest-contract.md`, `docs/test-matrices/traceability-matrix.md`

---

## Context

ADR-0001 made the frontend Lille-only (`59000` + `59800`) while keeping the backend
location-agnostic. It also introduced offline mock fallbacks that echoed the requested location.
In practice those fallbacks hid portal failures and wrote fabricated rows into
`data/properties.xlsx`.

Two further problems were observed:

- Portal-side location filters are unreliable. The live Bien'ici endpoint returned nationwide ads
  even when a postal code was supplied, so real listings from Rodez, Marseille, Paris, etc. were
  persisted during a Lille scan.
- The dashboard and `POST /api/scan` therefore showed a mix of mock data and out-of-scope cities.

The product requirement is now explicit: **never use mock data**, and **only ingest listings that
match the postal codes supplied in the scan request**. A source audit of each portal's current
search contract is still pending.

## Decision

1. **No fabricated listings.** The Bien'ici, PAP, Logic-Immo, and SeLoger adapters no longer have
   `_generate_fallback_listings` or `_mock_*` methods. `normalization.py` no longer exposes
   `FALLBACK_CITY`, `FALLBACK_POSTAL_CODE`, or `resolve_fallback_location`.
2. **Failures are typed and logged.** Adapters raise `ScrapingError` on transport, non-200, or
   malformed payload failures. `ScanListingsUseCase` catches the error per source, logs a warning
   with the source name and target postal codes, and continues with the remaining sources. A scan
   can therefore return partial real results; if every source fails it returns an empty result
   rather than fake data.
3. **Postal codes are authoritative after fetch.** `ScanFilter.matches_postal_code` normalizes
   French postal codes to five digits. `ScanListingsUseCase.execute` filters the fetched listings
   before deduplication, persistence, and notifications (notifications were removed in ADR-0006).
   `scanned_count` counts only
   in-scope listings.
4. **Retrieval prefers postal codes.** When a request supplies postal codes, adapters send the code
   in their existing location parameter (`postalCode`, `geo`, or `location`) and omit `city`.
   This is a best-effort optimization; the post-fetch filter remains the guarantee.
5. **The frontend scans by postal code only.** `ScanModal` sends `postal_codes` and no `city`. The
   scan modal uses explicit phases: form → scanning → success/error. The form card disappears while
   the scan runs, and the success card offers “Start new extraction” and “Back to dashboard”.
6. **Persistence starts clean.** `data/properties.xlsx` was reset to a header-only workbook because
   every stored row was either mock data or outside the Lille scope.
7. **Source audit is a tracked TODO.** Until each portal's current endpoint, location-filter
   parameter, pagination, and rate limits are verified, post-fetch filtering is the only guarantee.

## Alternatives Considered

| Alternative | Why rejected |
| :--- | :--- |
| Keep mocks behind an environment flag | Still risks fabricated rows in normal development and hides outages |
| Return `503` whenever any portal fails | Rejects useful partial results from healthy sources |
| Rely on portal-side postal filtering only | Demonstrated unreliable; nationwide data leaked into persistence |
| Filter only in the API response | Persists out-of-scope rows and pollutes future scans |
| Keep the workbook and delete mock rows manually | Non-Lille real rows and future regressions would remain untested |

## Consequences

**Positive**
- Every persisted listing is traceable to a live portal response and a requested postal code.
- Portal outages are visible in backend logs without blocking partial results.
- The scan modal gives clear progress and completion feedback.

**Negative / trade-offs**
- Strict filtering may yield few or zero listings while portal queries remain unverified.
- Scans can return duplicate-looking “empty” successes when all sources are down; operators must
  check logs.
- The workbook is empty until the next successful real scan.

**Enforcement**
- Architectural guard: `backend/tests/unit/test_architecture_boundary.py`
- Behavioral tests:
  - `backend/tests/unit/test_scanner.py::test_scan_discards_listings_outside_requested_postal_codes`
  - `backend/tests/unit/test_scanner.py::test_scan_logs_and_keeps_partial_results_when_a_source_fails`
  - `backend/tests/unit/test_scanner.py::test_scan_returns_empty_result_when_all_sources_fail`
  - `backend/tests/unit/test_scraper_failures.py::test_adapter_raises_scraping_error_on_transport_failure`
  - `backend/tests/unit/test_scraper_failures.py::test_adapter_raises_scraping_error_on_non_200`
  - `backend/tests/unit/test_api.py::test_scan_response_excludes_out_of_scope_postal_codes`
- Documentation updated: `docs/api/rest-contract.md`,
  `docs/architecture/system-overview.md`, `docs/test-matrices/traceability-matrix.md`,
  `docs/README.md`, `README.md`, `TODO.md`.

## Rollout / Migration

1. Deploy the backend changes together with the adapter updates.
2. `data/properties.xlsx` is reset to its header row; the first successful live scan repopulates it.
3. Run a Lille scan (`make run` or the dashboard) and confirm only `59000` / `59800` rows appear.
4. Complete the source audit in `TODO.md` before relying on scan volume.

Rollback: restore the previous adapters and workbook from version control. No external state or
schema migration is involved.

## References

- `backend/src/core/use_cases/scan_listings.py`
- `backend/src/core/entities/value_objects.py`
- `backend/src/adapters/scrapers/`
- `frontend/src/components/ScanModal.tsx`
- `frontend/src/components/ScanSuccessCard.tsx`
- `docs/adr/0001-lille-location-focus.md`
