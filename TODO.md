0. Business Plan
My initial idea was to design a real estate platform, that scans the real estate sell anouncments pool, and give really advanced, detailed and personalized indicators about each entity to be sold, so that an investor can really deep-dive and choose best candidate to invest in. For now I focus on Lille city, but more should be added later. 
Your task is to be super (!) CRITIC (!), to evaluate this business idea, so that you can improve this idea, decline it, or pivot it toward a better business idea. Be realistic yet ambitious. Follow a very rigorous methodology.
    - [ ] Define in the readme (in brief) and in docs/ (in details), the reason to exist of this project (main objectives).
    - [ ] Define the exact business scope of the project, and what is out-of-scope (main features).
    - [ ] Define its targeted customers, and the business-value for the customers.
    - [ ] Identify competitors of this project, and how we can differentiate.
    - [ ] Define the potential improvements and scaling of the project (new business segment, new customers...).
    - [ ] Define how we can make money from this project.
    - [ ] Annex: search the web and your real estate knowledge, to craft a complete list of needed data for the project to be working and usable in the real estate industry (main features in detail, with data requirement for each feature).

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

4. Refreshing data
    - [ ] If data was retieved more than 7 days ago, count the id has not retrieved and retrieve it again (TTL is a setting)
    - [ ] If entity id is not present in the scan anymore, maybe it means the entity is not to be sold anymore, so we should remove it from the list
    - [ ] In the force-refresh button, add a cooldown of 30 minutes, so that user can't spam the button and send too much works at the same time. (cooldown is a setting)
