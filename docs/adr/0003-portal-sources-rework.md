# ADR-0003 — Rework Portal Sources: Bien'ici Zone Search, ParuVendu, and Notaires

- **Status**: Accepted (raw capture/detail portions superseded by ADR-0004 and ADR-0005)
- **Date**: 2026-12-16
- **Deciders**: Project owner, AI pair programmer
- **Related**: ADR-0001, ADR-0002, `docs/api/rest-contract.md`,
  `docs/test-matrices/traceability-matrix.md`

---

> **Note**: Raw payload capture, detail enrichment, and the additive nested `investment` API block
> were introduced by ADR-0004 and ADR-0005. Statements below about list-only ParuVendu or deferred
> copropriété enrichment describe the original Phase 1 decision.

## Context

ADR-0002 made postal-code scoping authoritative and removed fabricated listings, but left four
scraping adapters whose live contracts were unverified. A live audit found:

- **Bien'ici**: the old request used unsupported location/filter keys, so results were unreliable.
  The working contract is `res.bienici.com/suggest.json?q={postal_code}` to resolve a city
  `zoneId`, followed by `www.bienici.com/realEstateAds.json` with `filters` JSON containing
  `zoneIdsByTypes: {"zoneIds": [...]}` and `filterType: "buy"`. `programme` ads leak into results
  and must be filtered out; `adType` can be `buy` or `prestige`.
- **PAP**: all listing paths returned Cloudflare `403`; not reachable for automated retrieval.
- **Logic-Immo / SeLoger**: hosts were dead or protected by DataDome / Cloudflare; no reliable
  public search contract.
- **ParuVendu**: server-rendered search pages work at
  `/immobilier/vente/{type}/?lo={postal_code}&p={page}` for `appartement`, `maison`, and
  `immeuble` (30 cards per page). `lo` is strictly postal-code scoped. List cards expose price,
  surface, type, city/department, room counts, DPE, seller link, date, and images. Detail pages
  eventually redirect to an anti-scraping captcha, so the adapter must not fetch each listing.
- **Notaires**: `www.notaires.fr` returns `403` (Imperva/Incapsula), while the public API on
  `www.immobilier.notaires.fr` is reachable:
  - `GET /pub-services/geo-consultation/v1/localites/suggestion?suggestion={postal_code}&size=10`
    resolves a postal code to a `localite` id.
  - `GET /pub-services/inotr-www-annonces/v1/annonces` exposes paginated sale summaries for
    `APP,MAI,IMM` with postal code, commune, surface, price, rooms, description, URL, and photo.
  - Some rows lack a surface and cannot satisfy `PropertyEntity`; they are skipped. Crawl-delay is
    10 seconds, so pagination should stay minimal.

The `sources` field in `ScanRequestSchema` was accepted but never honored. Filtering by source is
not useful for the dashboard, so it is removed instead of being implemented.

## Decision

1. **Replace PAP, Logic-Immo, and SeLoger with ParuVendu and Notaires.** Delete their adapters and
   tests, and wire `BienIciAdapter`, `ParuVenduAdapter`, and `NotairesAdapter` in `api/main.py` and
   `scripts/main.py`.
2. **Bien'ici uses city-zone resolution and the real filter schema.**
   `BienIciAdapter` resolves the requested postal code through `suggest.json`, prefers a `city`
   item whose `postalCodes` contains the code, and sends `zoneIdsByTypes` with supported
   `propertyType` values (`flat`, `house`, `building`) and `onTheMarket: [true]`. It paginates up to
   `total` with a 100-item page cap, filters to `adType` `buy`/`prestige`, and applies the
   `ScanFilter` postal-code authority before returning entities.
3. **ParuVendu parses list cards only, with BeautifulSoup.**
   The adapter queries `/immobilier/vente/{appartement|maison|immeuble}/?lo={postal_code}&p={page}`,
   parses `div.blocAnnonce` cards, extracts the canonical URL from the base64 `data-o` attribute (or
   anchor fallback), and normalizes price, surface, city, department, rooms/bedrooms, DPE, date,
   seller type, and images. Because list cards show only city/department (not the exact postal
   code), the adapter treats the `lo` search scope as authoritative, rejects cards whose department
   does not match the requested code, and never requests detail pages.
4. **Notaires uses the public `immobilier.notaires.fr` JSON API.**
   The adapter resolves the postal code to localite ids through the suggestion endpoint, requests
   `typeBiens=APP,MAI,IMM&typeTransactions=VENTE` in pages of 100, maps `APP`/`MAI`/`IMM` to
   `APARTMENT`/`HOUSE`/`BUILDING`, skips viager/unsupported rows and rows without positive price or
   surface, and records emoluments/reference/photo metadata in `extra_attributes`.
5. **BeautifulSoup is an approved adapter-only dependency.**
   `beautifulsoup4==4.15.0` is declared in `pyproject.toml`/`uv.lock`. It is used only by HTML
   scraper adapters; `core/` and `ports/` remain dependency-free of parsing libraries.
6. **`ListingSourcePort` is typed with `ScanFilter`.**
   `fetch_listings(self, scan_filter: ScanFilter)` replaces the untyped `object` parameter, using a
   `TYPE_CHECKING` import to avoid a port/core import cycle.
7. **`sources` is discarded from the scan API.**
   Remove `ScanRequestSchema.sources` and its REST contract row. The scanner always queries all
   configured live sources; clients select scope by location/filter criteria only.
8. **Copropriété enrichment stays out of Phase 1.**
   Existing text-based extraction remains, but detailed copro fields (occupied lots, charges per
   lot, taxes, procedures from detail pages) are deferred to a separate change to avoid extra
   per-listing requests and captcha/rate-limit risk.

## Alternatives Considered

| Alternative | Why rejected |
| :--- | :--- |
| Keep PAP / Logic-Immo / SeLoger with mocks | Fabricates or hides unavailable data; violates ADR-0002 |
| Fetch ParuVendu detail pages per listing | Triggers captcha after a short burst; unnecessary for Phase 1 fields |
| Geocode cities / resolve ParuVendu city slugs | `?lo={postal_code}` already scopes searches and avoids extra services |
| Use `www.notaires.fr` HTML pages | Returns `403` for automated requests; the `immobilier.notaires.fr` JSON API is accessible |
| Implement `sources` filtering in the use case | Not useful for the dashboard and adds surface area before it is needed |
| Use regex-only HTML parsing for ParuVendu | Fragile with nested markup/variants; BeautifulSoup was approved and is typed |

## Consequences

**Positive**
- Lille scans can retrieve real listings from three reachable, distinct portals.
- Bien'ici zone filtering works with the verified API schema and excludes `programme` ads.
- ParuVendu requests stay list-only and avoid captcha-triggering detail traffic.
- Notaires adds notarial sale inventory with strong location metadata (postal code, commune,
  quartier, INSEE).
- The API contract is narrower: no dead `sources` field.

**Negative / trade-offs**
- ParuVendu cards do not expose the exact postal code; correctness relies on `lo` scope plus the
  department guard. Cross-city listings within the same department could require detail validation
  later.
- Notaires rows without surface are skipped (roughly 20% of sampled Lille rows), reducing volume.
  Notaires has a crawl-delay of 10 seconds, so avoid aggressive polling.
- ParuVendu anti-scraping measures may still throttle; the adapter fails with `ScrapingError` and
  the scan continues with remaining sources.
- Bien'ici `suggest.json` can return neighborhood aliases before the city item; the adapter
  explicitly prefers `type == "city"`.

**Enforcement**
- Architectural guard: `backend/tests/unit/test_architecture_boundary.py`
- Behavioral tests:
  - `backend/tests/unit/test_bienici_adapter.py::test_bienici_request_params_use_zone_ids_and_filters`
  - `backend/tests/unit/test_bienici_adapter.py::test_bienici_fetch_listings_scopes_postal_code_and_skips_programmes`
  - `backend/tests/unit/test_paruvendu_adapter.py::test_paruvendu_parse_listing_page_maps_card_fields`
  - `backend/tests/unit/test_paruvendu_adapter.py::test_paruvendu_fetch_uses_exact_postal_code_and_respects_limit`
  - `backend/tests/unit/test_notaires_adapter.py::test_notaires_fetch_uses_localite_search_and_filters_rows`
  - `backend/tests/unit/test_scraper_failures.py::test_adapter_raises_scraping_error_on_transport_failure`
  - `backend/tests/unit/test_scraper_failures.py::test_adapter_raises_scraping_error_on_non_200`
- Documentation updated: `docs/api/rest-contract.md`, `docs/architecture/system-overview.md`,
  `docs/test-matrices/traceability-matrix.md`, `docs/README.md`, `README.md`, `TODO.md`,
  `AGENTS.md`, `backend/AGENTS.md`, `.agents/rules/architecture.md`.

## Rollout / Migration

1. Deploy backend adapters and composition-root wiring together.
2. Remove `sources` from any client payloads; unknown extra fields are ignored by Pydantic, but
   update dashboards/tests to stop sending it.
3. Run a Lille scan (`59000` + `59800`) and confirm listings carry `source` values `bienici`,
   `paruvendu`, or `notaires` and only requested postal codes.
4. Monitor adapter logs for `ScrapingError` from any portal; the scan continues on partial results.

Rollback: restore the previous adapter modules and `ListingSourcePort` signature from version
control. No persistence schema migration is required.

## References

- `backend/src/adapters/scrapers/bienici.py`
- `backend/src/adapters/scrapers/paruvendu.py`
- `backend/src/adapters/scrapers/notaires.py`
- `backend/src/ports/listing_source.py`
- `backend/src/adapters/api/schemas.py`
- `pyproject.toml` (`beautifulsoup4`)
- `docs/adr/0002-no-mock-fallbacks-and-strict-postal-scoping.md`
