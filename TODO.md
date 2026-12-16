1. Data sources
    - [x] Provide multiple verified live sources: Bien'ici, ParuVendu, and Notaires. PAP, Logic-Immo,
          and SeLoger were dropped after live audits failed (see `docs/adr/0003-portal-sources-rework.md`).
    - [x] Audit each live portal's endpoint, location/postal-code filter parameter, pagination, and
          rate limits. `ScanListingsUseCase` still post-filters every listing by requested postal
          code as the authoritative guarantee.
    - [ ] Optionally add further verified sources without weakening strict postal-code scoping.

2. Focus for now, only on results for "Lille" in France (North of France)
    - [x] Frontend dashboard and CLI default to Lille (`59000` + `59800`) while the backend stays
          location-agnostic.

3. Get details about co-propriété (if the property is in a co-propriété, get the number of lots, the number of occupied lots, the amount of charges per lot, annual taxes, annual charges)
