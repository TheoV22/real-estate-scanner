1. Data sources
    - [x] Provide multiple verified live sources: Bien'ici, ParuVendu, and Notaires. PAP, Logic-Immo,
          and SeLoger were dropped after live audits failed (see `docs/adr/0003-portal-sources-rework.md`).
    - [x] Audit each live portal's endpoint, location/postal-code filter parameter, pagination, and
          rate limits. `ScanListingsUseCase` still post-filters every listing by requested postal
          code as the authoritative guarantee.
    - [x] Preserve complete raw portal payloads before normalization (`data/raw/{source}.jsonl`)
          and document each source's structure, fields, and retrieval filters under `docs/sources/`
          (see `docs/adr/0004-raw-capture-and-slim-api.md`).
    - [ ] Optionally add further verified sources without weakening strict postal-code scoping.

2. Focus for now, only on results for "Lille" in France (North of France)
    - [x] Frontend dashboard and CLI default to Lille (`59000` + `59800`) while the backend stays
          location-agnostic.

3. Get details about co-propriété and investment data
    - [x] Structured `InvestmentProfile` domain model, additive nested `investment` API block, and
          dashboard investment sections (see `docs/adr/0005-detail-enrichment-and-investment-profile.md`).
    - [x] Resumable, polite detail-page enrichment pass (`make enrich`, default 20/source/run,
          7-day TTL, paced per portal, stops source on captcha/throttling) with structured raw
          detail storage (`data/raw/{source}.jsonl`, no raw ParuVendu HTML).
    - [x] Enrich Bien'ici, ParuVendu, and Notaires with copropriété details, fees, price history,
          energy diagnostics, structure/amenities, proximity, and contact metadata where exposed.
    - [ ] Schedule enrichment automatically (cron/timer) and add integration coverage for the full
          scan → enrich → Excel → API vertical slice.
    - [ ] Backfill/inspect remaining portal-specific gaps (occupied lots, charges per lot where
          portals expose them; currently nullable fields).
