# ADR-0006 — Remove Computed/Static Fields and Add On-Demand Detail API

- **Status**: Accepted
- **Date**: 2026-12-20
- **Deciders**: Project owner, AI pair programmer
- **Related**: ADR-0002, ADR-0004, ADR-0005, `docs/api/rest-contract.md`,
  `docs/architecture/system-overview.md`, `docs/test-matrices/traceability-matrix.md`

---

## Context

The scanner had accumulated fields that were not obtainable from the raw data-source contracts:
a static market benchmark map, a valuation/scoring block (`ValuationEntity`, `DealScore`), and
scraper-inferred opportunity signals (`has_renovation_potential`, `is_entire_building`,
`is_subdividable`, `keywords_detected`, `proximity`) plus unpopulated yield estimates. These
values were presented as facts in the dashboard but depended on hard-coded assumptions.

At the same time, the dashboard exposed only a single summary payload, so clicking a card could
not show the richer data already persisted in `InvestmentProfile` and the Excel store.

## Decision

1. **Expose only raw-source data or directly derived facts.**
   Remove the valuation/scoring block, static benchmarks, deal-score filtering/notifications, and
   scraper-inferred signals from the domain, services, API, Excel schema, frontend, and tests.
   Delete `EvaluateDealUseCase`, `ValuationEntity`, `DealScore`, `NotificationPort`/in-memory
   notifier, `/api/benchmarks`, and `deal_score`/`high_yield_count`.
2. **Keep trivial, directly-inferred fields.**
   `price_per_sqm`, `annual_charges`, `is_thermal_sieve`, `is_private_seller`, `photos_count`,
   floor flags, ML helpers, and text-based `features`/`building_condition` inference remain.
   The `estimated_*` yield fields and `InvestmentProfile.proximity` are removed.
3. **Split list and detail API contracts.**
   `GET /api/properties` and `POST /api/scan` return the slim 16-field
   `PropertySummaryResponseSchema`. `GET /api/properties/{id}` returns the full
   `PropertyDetailResponseSchema` including `investment`.
4. **Add on-demand single-property enrichment.**
   `POST /api/properties/{id}/enrich` wires `EnrichPropertyUseCase`, reusing the
   `ListingDetailSourcePort` adapters, raw-payload store, and 7-day TTL. Outcomes map to
   `200` (`ENRICHED`/`ALREADY_FRESH`), `404` (`NOT_FOUND`), `409` (`NO_RAW_PAYLOAD`/
   `UNSUPPORTED_SOURCE`), and `503` (`SOURCE_BLOCKED`/`SCRAPING_FAILED`).
5. **Clean Excel schema without legacy migration.**
   `EXCEL_COLUMNS` drops to 28 columns (no valuation/opportunity columns). Existing workbooks
   are not migrated; the file is rebuilt from a fresh scan.
6. **Frontend uses the detail API and drops valuation UI.**
   Cards fetch the detail payload when clicked; the modal shows detail fields, investment
   enrichment, and an "Enrich from portal" action. Deal-score filters/metrics/badges and
   prefilled budget/surface values are removed while operational scan defaults remain.

## Consequences

**Positive**
- Every displayed field is sourced from portal data or a direct derivation.
- List payloads stay small while the detail modal exposes full persisted detail.
- On-demand enrichment is explicit, polite (same adapters/TTL), and maps failures to HTTP status.

**Negative / trade-offs**
- The Excel column schema is a breaking change; existing `data/properties.xlsx` must be
  regenerated (explicitly accepted — no legacy migration code).
- Opening a card now costs an extra `GET` request; enrichment is subject to portal rate limits.
- Some previously displayed UI signals (valuation badges, gross yield, proximity chips) are gone.

## Enforcement

- `backend/tests/unit/test_api.py` — slim list contract, full detail contract, enrich outcomes
  (`200`/`404`/`409`/`503`), freshness reuse.
- `backend/tests/unit/test_scanner.py` — dedup/persistence without evaluator or notifier.
- `backend/tests/unit/test_property.py`, `test_investment.py`, `test_excel_repository.py` —
  removed fields absent; ML/serialization round-trip.
- Adapter tests (`test_bienici_adapter.py`, `test_paruvendu_adapter.py`,
  `test_notaires_adapter.py`) — mapped fields updated, removed signals no longer asserted.
- `cd frontend && npm run build` — TypeScript contract and component build gate.

## Rollout / Migration

1. Deploy backend + frontend together.
2. Rebuild `data/properties.xlsx` with a fresh scan (`make run`); no legacy migration is
   implemented.
3. Optionally run `make enrich` or use the modal's enrich action to populate detail profiles.

## References

- `backend/src/core/entities/property.py`, `investment.py`
- `backend/src/core/use_cases/enrich_listings.py`, `scan_listings.py`
- `backend/src/adapters/api/schemas.py`, `routes/properties.py`, `routes/scan.py`
- `backend/src/adapters/storage/excel_repository.py`
- `frontend/src/types/property.ts`, `services/api.ts`, `hooks/usePropertyDetail.ts`
- `docs/api/rest-contract.md`
