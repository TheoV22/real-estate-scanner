# ADR-0005 — Structured Investment Enrichment and Resumable Detail Pass

- **Status**: Accepted (amended by ADR-0006)
- **Date**: 2026-12-19
- **Deciders**: Project owner, AI pair programmer
- **Related**: ADR-0003, ADR-0004, `docs/api/rest-contract.md`,
  `docs/architecture/system-overview.md`, `docs/sources/*.md`

---

## Context

ADR-0004 captured complete summary payloads but intentionally deferred detail-page enrichment. That
left investment-critical fields unavailable in the dashboard: copropriété lot counts, annual
charges, procedures, agency/notary fees, price history, DPE/GES details, exact Carrez/land
surfaces, heating/condition, amenities, and contact metadata. ParuVendu is HTML-only and
captcha-sensitive; Notaires enforces a long crawl delay; fetching detail pages inline during
`POST /api/scan` would make scans slow and fragile.

The dashboard also needs the enrichment to be visible without leaking the full domain entity or raw
payloads into the API.

## Decision

1. **Separate detail-enrichment contract.**
   Add `ListingDetailSourcePort` with `source_name`, `detail_delay_seconds`,
   `async fetch_detail(raw) -> RawListing`, and `apply_detail(raw, entity) -> PropertyEntity`.
   Adapters implement both `ListingSourcePort` and `ListingDetailSourcePort`; the scan path stays
   summary-only.

2. **Frozen investment domain model.**
   Add `InvestmentProfile` and `PriceHistoryEntry` in `backend/src/core/entities/investment.py`
   and attach `investment` to `PropertyEntity`. All fields are optional; serialization is
   JSON-safe (`to_dict` / tolerant `from_dict`) and history prices must be positive. Structured
   investment data lives in the domain and is persisted as a compact JSON column
   (`investment_json`) in Excel.

3. **Raw detail persistence is structured and separate from summary payloads.**
   Extend `RawListing` with `detail_payload`, `detail_fetched_at`, and `detail_schema_version`.
   `JsonlRawListingRepository` stores these fields and merges latest records so a summary refresh
   never erases previously fetched detail data. ParuVendu stores a compact structured extraction
   (`title`, `description`, `reference`, dates, fees, `copro`, `characteristics`, `energy`,
   `contact`, `images`, `has_georisques_mention`) — never the ~300 KB HTML page.

4. **Resumable, polite enrichment use case.**
   `EnrichListingsUseCase` selects stale (default TTL 7 days) in-scope properties per source,
   finds their raw summary, fetches at most a configurable batch (default 20 per source per run),
   sleeps `detail_delay_seconds` between actual requests (Bien'ici 0.5 s, ParuVendu 3 s,
   Notaires 10 s), persists raw detail first, then calls `PropertyRepositoryPort.update_properties`.
   Failures/missing raw payloads are logged and count toward the batch cap. `PortalBlockedError`
   (captcha/throttling/non-200 block) stops that source for the run while keeping already persisted
   enrichment. The pass is exposed as `make enrich` / `scripts/enrich.py` with Lille defaults and
   location-agnostic flags.

5. **Additive API block and dashboard sections.**
   Keep the 18 existing top-level `PropertyResponseSchema` fields and add one nested `investment`
   field (`InvestmentResponseSchema`, with `price_history`). The frontend mirrors the types and
   renders a dedicated `InvestmentDetails` component in the detail modal. Routes stay thin; the
   schema maps `PropertyEntity.investment` via `from_profile`.

6. **Update source contracts and operators.**
   Each adapter now documents its detail endpoint/selectors, paced delay, and structured detail
   fields in `docs/sources/{bienici,paruvendu,notaires}.md`. The REST contract documents the
   nested `investment` block and enrichment CLI.

## Alternatives Considered

| Alternative | Why rejected |
| :--- | :--- |
| Fetch details inline during `/api/scan` | Slow scans, captcha risk, partial failures corrupt the scan path |
| Store raw ParuVendu HTML in JSONL | Huge payload growth (~300 KB/listing) and re-parsing cost; structured extraction is auditable and compact |
| Add all new fields as flat top-level API keys | Breaks the slim contract and forces frontend type churn; nested block groups domain concepts cleanly |
| Put enrichment state only in memory | Not resumable across runs and loses TTL/provenance after restart |
| Reuse summary payload field for detail data | Next scan would overwrite enrichment; separate detail fields prevent data loss |

## Consequences

**Positive**
- Dashboard can display copropriété, fees, price history, diagnostics, structure, amenities, and
  contact data from one nested `investment` block.
- Detail fetching is rate-limited, capped, resumable, and safe to stop on captcha/throttling.
- ParuVendu detail storage stays small and structured.
- Summary scans remain fast and decoupled from heavy detail requests.

**Negative / trade-offs**
- `data/raw/{source}.jsonl` can hold both summary and detail records; size still grows append-only.
- Updating existing Excel rows currently rewrites the workbook and matches by `external_id`.
- Enrichment returns partial profiles when portals omit fields; all values remain nullable.
- Notaires detail pass is intentionally slow (10 s between requests).

**Enforcement**
- `backend/tests/unit/test_enrich_listings.py` — TTL skip, cap, pacing, blocked-source stop,
  failure accounting, raw-then-property persistence.
- `backend/tests/unit/test_raw_listing_repository.py` — detail round-trip and preservation across
  summary refresh.
- Adapter tests in `test_bienici_adapter.py`, `test_paruvendu_adapter.py`, `test_notaires_adapter.py`
  (detail fetch, mapping/merge, blocked response).
- `backend/tests/unit/test_excel_repository.py` — investment JSON round-trip and in-place update.
- `backend/tests/unit/test_api.py::test_property_response_matches_frontend_contract` — additive
  nested investment contract.

## Rollout / Migration

1. Apply code and tests together; existing Excel rows remain valid because the new
   `investment_json` column is appended and absent cells deserialize to an empty profile.
2. Scan Lille (or another scope) with `make run` to populate raw summaries, then run
   `make enrich -- --batch-limit 20` to fetch structured detail data in polite batches.
3. Re-run a scan: existing rows are not duplicated and stored raw details survive summary refreshes.
4. Rebuild the frontend (`npm run build`); the detail modal shows the investment sections when data
   is present.

Rollback: remove the `investment` response/schema and `InvestmentDetails` rendering, stop running
`scripts/enrich.py`; keep or delete `investment_json` and detail fields without affecting existing
summary rows. Re-running `make run` restores summary-only persistence.

## Amendment (2026-12-20, ADR-0006)

- Top-level API now uses two schemas: slim `PropertySummaryResponseSchema` for list/scan and
  `PropertyDetailResponseSchema` for `GET /api/properties/{id}` and
  `POST /api/properties/{id}/enrich`. `valuation` and computed/opportunity fields were removed.
- Detail enrichment is also exposed on demand via `EnrichPropertyUseCase`; the batch CLI path
  remains unchanged.
- Excel columns were reduced to 28 with no legacy migration; rebuild `data/properties.xlsx`.

## References

- `backend/src/core/entities/investment.py`
- `backend/src/core/use_cases/enrich_listings.py`
- `backend/src/ports/listing_detail_source.py`
- `backend/src/adapters/storage/jsonl_raw_repository.py`
- `backend/src/adapters/api/schemas.py`
- `frontend/src/components/InvestmentDetails.tsx`
- `scripts/enrich.py`, `Makefile`
- `docs/adr/0006-remove-computed-fields-and-on-demand-detail.md`
