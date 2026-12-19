# System Overview — Real Estate Scanner

> **Status**: Living document. Update it whenever topology, layer contracts, ports, or data flow
> change. Diagrams use Mermaid and follow `.agents/rules/documentation.md`.

---

## 1. Purpose

Real Estate Scanner discovers French property listings, normalizes them into a single domain
contract, evaluates investment attractiveness (price/m² discount and gross rental yield), persists
them locally, and exposes them through a FastAPI API and a React dashboard.

**Users**: individual investors/analysts (dashboard) and operators (CLI scan).

---

## 2. System Context

```mermaid
graph LR
    User["Investor / Analyst"] --> UI["React Dashboard (Vite :3000)"]
    Operator["CLI Operator"] --> CLI["scripts/main.py"]
    Operator --> ENRICHCLI["scripts/enrich.py"]
    UI --> API["FastAPI API (:8000)"]
    CLI --> Core["Domain / Use Cases"]
    ENRICHCLI --> Core
    API --> Core
    Core --> Portals["French Portals<br/>Bien'ici, ParuVendu, Notaires"]
    Core --> Store["Excel Workbook<br/>data/properties.xlsx"]
    Core --> Raw["Raw JSONL Store<br/>data/raw/{source}.jsonl"]
    Core --> Alerts["In-Memory Deal Alerts"]
```

External portals are accessed through `ListingSourcePort` adapters. There is no database and no
authentication layer today; the Excel workbook is the system of record for normalized entities and
the append-only JSONL raw store preserves complete portal payloads.

---

## 3. Container / Component Topology

```mermaid
graph TD
    subgraph Frontend["Frontend"]
        APP["App.tsx + components"]
        SVC["services/api.ts"]
    end

    subgraph Backend["Backend (Hexagonal)"]
        subgraph Adapters["Adapters"]
            API["FastAPI routers + schemas"]
            SCR["Scraper adapters<br/>raw loaders + mappers"]
            XLS["ExcelPropertyRepository"]
            RAW["JsonlRawListingRepository"]
            NOTIF["InMemoryNotificationAdapter"]
        end
        subgraph Ports["Ports"]
            P1["ListingSourcePort"]
            P2["PropertyRepositoryPort"]
            P4["RawListingRepositoryPort"]
            P3["NotificationPort"]
            P5["ListingDetailSourcePort"]
        end
        subgraph Core["Core"]
            SCAN["ScanListingsUseCase"]
            ENRICH["EnrichListingsUseCase"]
            EVAL["EvaluateDealUseCase"]
            GET["GetPropertiesUseCase"]
            ENT["PropertyEntity + investment profile<br/>RawListing + Value Objects"]
        end
    end

    APP --> SVC
    SVC --> API
    API --> SCAN
    API --> GET
    SCR -. "implements" .-> P1
    SCR -. "implements" .-> P5
    XLS -. "implements" .-> P2
    RAW -. "implements" .-> P4
    NOTIF -. "implements" .-> P3
    SCAN --> P1
    SCAN --> P2
    SCAN --> P4
    SCAN --> P3
    ENRICH --> P5
    ENRICH --> P2
    ENRICH --> P4
    SCAN --> EVAL
    EVAL --> ENT
    GET --> P2
```

---

## 4. Layer Contract

| Layer | Location | Responsibility | Forbidden |
| :--- | :--- | :--- | :--- |
| **Core** | `backend/src/core/` | Entities, value objects, invariants, use-case orchestration | Frameworks, I/O, infrastructure imports |
| **Ports** | `backend/src/ports/` | `typing.Protocol` contracts | Concrete adapters, drivers |
| **Adapters** | `backend/src/adapters/` | HTTP, scraping, Excel, notifications | Business rules, cross-adapter imports |
| **Composition roots** | `api/main.py`, `scripts/main.py` | Wire concrete dependencies | Domain logic |
| **Frontend** | `frontend/src/` | Presentation, typed API client | Business rules, direct `fetch` in components |

Dependency direction is strictly inward. `backend/tests/unit/test_architecture_boundary.py`
enforces core purity.

---

### Portal adapters

| Adapter | Source | Summary contract | Detail enrichment & notes |
| :--- | :--- | :--- | :--- |
| `BienIciAdapter` | `bienici` | `suggest.json` → `realEstateAds.json` with `zoneIdsByTypes` | `GET realEstateAd.json?id={id}`, full detail JSON, 0.5 s delay. Resolves postal code to a city zone, skips `programme` ads and unsupported `adType` values; raw payload is the complete ad object |
| `ParuVenduAdapter` | `paruvendu` | Server-rendered list cards at `?lo={postal_code}&p={page}` | Fetches stored detail URL only in enrichment pass, extracts compact structured JSON (no raw HTML stored), 3 s delay, stops source on captcha/throttling. Summary payload preserves card fields plus card HTML/attributes; department guard + authoritative post-filter |
| `NotairesAdapter` | `notaires` | `immobilier.notaires.fr` public JSON API | `GET .../annonces/v1/annonces/{id}`, complete annonce JSON with price history/copro/diagnostics/contact, 10 s delay. Resolves postal code to localite id, requests `APP,MAI,IMM` sales, skips rows without surface when mapping; raw payload is the full row plus search metadata |

Each adapter implements two contracts:

- `ListingSourcePort`: `fetch_raw_listings(scan_filter)` returns `RawListing` records with complete
  summary payloads, and `map_raw_listing(raw)` projects one record into a `PropertyEntity`
  (including summary `InvestmentProfile`) or `None`.
- `ListingDetailSourcePort`: `fetch_detail(raw)` returns a copy carrying structured
  `detail_payload` + `detail_fetched_at`, and `apply_detail(raw, entity)` merges it into the
  entity's investment profile and mirrored fields. `source_name` and `detail_delay_seconds` let
  `EnrichListingsUseCase` pace each source.

`EnrichListingsUseCase` is run by `scripts/enrich.py` (`make enrich`): skips listings whose
`detail_fetched_at` is within TTL (default 7 days), selects in-scope stale properties per source,
caps attempts per source (default 20/run), sleeps between actual detail requests, persists raw
detail payloads before updating Excel, logs/counts failures toward the cap, and stops that source
on `PortalBlockedError` while keeping prior enrichment.

Per-source endpoints, filters, detail fields, and field inventories are documented in
[`docs/sources/`](../sources/README.md).

All live adapters are wired in both composition roots and raise `ScrapingError` on transport or
payload failures; `ScanListingsUseCase` logs and skips a failing source.

---

## 5. Domain Model

```mermaid
classDiagram
    class PropertyEntity {
      +str id
      +str source
      +str external_id
      +str title
      +PropertyType property_type
      +Price price
      +SurfaceArea surface
      +str city
      +str postal_code
      +str url
      +ValuationEntity valuation
      +InvestmentProfile investment
      +float price_per_sqm()
      +bool is_private_seller()
      +bool is_thermal_sieve()
      +bool is_ground_floor()
      +bool is_top_floor()
      +dict to_dict()
      +dict to_ml_features()
    }

    class Price {
      +float amount
    }

    class SurfaceArea {
      +float square_meters
    }

    class Coordinates {
      +float latitude
      +float longitude
    }

    class ValuationEntity {
      +float estimated_market_price_per_sqm
      +float estimated_gross_yield
      +DealScore deal_score
      +float discount_percentage
      +bool is_attractive()
    }

    class DealScore {
      <<enumeration>>
      EXCELLENT
      HIGH_YIELD
      FAIR
      OVERPRICED
      UNKNOWN
    }

    class InvestmentProfile {
      +datetime detail_fetched_at
      +str reference
      +bool is_coprop
      +int coprop_lots_count
      +float coprop_annual_charges
      +EnergyGrade energy_grade
      +tuple price_history
      +dict to_dict()
      +InvestmentProfile from_dict(data)
    }

    class PriceHistoryEntry {
      +float price
      +datetime date
      +str variation
      +float delta_amount
      +float delta_percentage
    }

    PropertyEntity --> Price
    PropertyEntity --> SurfaceArea
    PropertyEntity --> Coordinates
    PropertyEntity --> ValuationEntity
    PropertyEntity --> InvestmentProfile
    InvestmentProfile --> PriceHistoryEntry
    ValuationEntity --> DealScore
```

### Core invariants

| ID | Invariant | Component |
| :--- | :--- | :--- |
| `INV-001` | Price must be strictly positive | `Price.__post_init__` |
| `INV-002` | Surface must be strictly positive | `SurfaceArea.__post_init__` |
| `INV-003` | Latitude ∈ [-90, 90], longitude ∈ [-180, 180] | `Coordinates.__post_init__` |
| `INV-004` | `price_per_sqm = price / surface` | `PropertyEntity.price_per_sqm` |
| `INV-005` | Deduplicate by `external_id` before persistence | `ScanListingsUseCase` |
| `INV-006` | Deal score derives from discount + gross yield thresholds | `EvaluateDealUseCase` |
| `INV-007` | Gross yield = annual rent / price × 100 | `EvaluateDealUseCase` |
| `INV-008` | DPE F/G marks a thermal sieve | `PropertyEntity.is_thermal_sieve` |
| `INV-009` | Private sellers have no agency commission | `PropertyEntity.is_private_seller` |
| `INV-010` | Core has zero infrastructure imports | boundary test |
| `INV-015` | Location filters use exact city matching and 5-digit postal-code set membership | `ExcelPropertyRepository._matches_filter` |
| `INV-016` | A multi-postal-code scan fans out to one fetch per code | `ScanListingsUseCase._location_targets` |
| `INV-017` | Scans discard listings outside requested postal codes before valuation/persistence; portal failures are logged and skipped, never replaced by mocks | `ScanFilter.matches_postal_code`, `ScanListingsUseCase.execute` |
| `INV-018` | Complete raw portal payloads are captured and persisted before normalization; unmappable rows remain in the raw store | `RawListing`, `JsonlRawListingRepository`, `ScanListingsUseCase._fetch_all_sources` |
| `INV-019` | The use case applies the authoritative filter (postal code, price, surface, type) after mapping; adapters may only pre-filter | `ScanFilter.matches_listing` |
| `INV-020` | The API returns exactly the 19 frontend-contract top-level fields (18 original + nested `investment` block); domain-only and raw fields never leak verbatim | `PropertyResponseSchema` |
| `INV-021` | `InvestmentProfile` serializes to JSON-safe primitives, deserializes tolerantly, and rejects non-positive price-history entries | `InvestmentProfile`, `PriceHistoryEntry` |
| `INV-022` | Detail enrichment is resumable and polite: fresh listings (within TTL) are skipped, attempts per source are capped, delay is applied between actual detail requests, and failures/missing raw payloads count toward the cap | `EnrichListingsUseCase` |
| `INV-023` | A blocked detail source (`PortalBlockedError`) stops that source for the run while already-persisted enrichment from earlier items is kept | `EnrichListingsUseCase.execute` |
| `INV-024` | Detail payloads are stored separately from summary payloads (structured JSON, never raw ParuVendu HTML) and preserved across later summary refreshes | `RawListing`, `JsonlRawListingRepository` |

Full mapping with test paths: `docs/test-matrices/traceability-matrix.md`.

---

## 6. Request Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor Client as "React Dashboard"
    participant Router as "FastAPI Router"
    participant UseCase as "GetPropertiesUseCase"
    participant Port as "PropertyRepositoryPort"
    participant Excel as "ExcelPropertyRepository"

    Client->>Router: GET /api/properties?postal_codes=59000&postal_codes=59800
    Router->>Router: Validate query params
    Router->>UseCase: list_properties(filters)
    UseCase->>Port: list_properties(filters)
    Port-->>Excel: concrete adapter
    Excel-->>UseCase: list[PropertyEntity]
    UseCase-->>Router: list[PropertyEntity]
    Router->>Router: map to PropertyResponseSchema
    Router-->>Client: 200 JSON
```

## 7. Scan Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor Client as "Dashboard / CLI"
    participant Scan as "ScanListingsUseCase"
    participant Sources as "ListingSourcePort[]"
    participant Raw as "RawListingRepositoryPort"
    participant Repo as "PropertyRepositoryPort"
    participant Eval as "EvaluateDealUseCase"
    participant Notify as "NotificationPort"

    Client->>Scan: execute(ScanFilter)
    Scan->>Scan: expand postal codes into one target per code
    loop each location target × source
        Scan->>Sources: fetch_raw_listings(target)
        alt source failure
            Sources-->>Scan: ScrapingError (logged and skipped)
        else source success
            Sources-->>Scan: list[RawListing]
            Scan->>Raw: save_raw_listings(raw) (best-effort)
            Scan->>Sources: map_raw_listing(raw) for each record
            Sources-->>Scan: PropertyEntity | None
        end
    end
    Scan->>Scan: discard listings failing matches_listing
    Scan->>Repo: get_existing_ids()
    Repo-->>Scan: set[external_id]
    loop new listings only
        Scan->>Eval: execute(property)
        Eval-->>Scan: property + ValuationEntity
    end
    Scan->>Repo: save_properties(new_items)
    Scan->>Notify: send_deal_alert(attractive deals)
    Scan-->>Client: ScanResult
```

## 8. Detail Enrichment Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor Operator as "CLI Operator (make enrich)"
    participant Enrich as "EnrichListingsUseCase"
    participant Repo as "PropertyRepositoryPort"
    participant Raw as "RawListingRepositoryPort"
    participant Source as "ListingDetailSourcePort[]"

    Operator->>Enrich: execute(ScanFilter, batch_limit)
    Enrich->>Repo: list_properties(limit=10_000)
    Repo-->>Enrich: stored PropertyEntity[]
    loop each detail source
        Enrich->>Enrich: select stale in-scope properties for source
        loop up to batch limit (failures count)
            Enrich->>Raw: get_raw_listing(source, external_id)
            alt raw missing or fetch raises ScrapingError
                Raw-->>Enrich: None / failure logged and counted
            else PortalBlockedError
                Source-->>Enrich: captcha/throttling
                Enrich->>Enrich: stop this source, keep prior persisted results
            else detail fetched
                Source-->>Enrich: RawListing with structured detail_payload
                Enrich->>Raw: save_raw_listings([raw_with_detail])
                Enrich->>Enrich: apply_detail(raw, entity) + stamp provenance
                Enrich->>Repo: update_properties([enriched])
            end
        end
    end
    Enrich-->>Operator: EnrichmentResult(counts, blocked_sources, ids)
```

---

## 9. Runtime & Persistence

| Component | Address / Path | Notes |
| :--- | :--- | :--- |
| FastAPI | `http://localhost:8000` | OpenAPI at `/docs`, health at `/api/health` |
| React dev server | `http://localhost:3000` | Vite proxy `/api` → `:8000` |
| Excel store | `data/properties.xlsx` | Normalized system of record; includes `investment_json`; created on first use; header styled by adapter; `update_properties` matches by `external_id` |
| Raw JSONL store | `data/raw/{source}.jsonl` | Append-only summary payloads plus structured detail fields (`detail_payload`, `detail_fetched_at`, `detail_schema_version`); latest record wins per listing, detail preserved; git-ignored |
| Enrichment CLI | `make enrich` / `scripts/enrich.py` | Default Lille `59000,59800`; flags `--city`, `--postal-codes`, `--batch-limit` (default 20), `--ttl-days` (default 7), `--excel`, `--raw-dir` |
| Detail pacing | Per adapter | Bien'ici 0.5 s · ParuVendu 3.0 s · Notaires 10.0 s between actual detail requests |
| Benchmark data | `EvaluateDealUseCase` constants | Static city price/rent map |

`data/properties.xlsx` is generated and git-ignored; the adapter recreates it with the current
`EXCEL_COLUMNS` header on first use. The dashboard is specialised to Lille via
`frontend/src/config/location.ts` (`59000` + `59800`); the backend stays location-agnostic.

Excel columns are defined by `EXCEL_COLUMNS` in `ExcelPropertyRepository` and now end with
`investment_json` (compact JSON of `InvestmentProfile`); older rows without the cell deserialize to
an empty profile. Changing the schema requires a round-trip test update and an ADR/migration note.

---

## 10. Known Gaps / Next Steps

- `backend/tests/integration/` is empty — add a real vertical slice (scan → enrichment → Excel → API).
- No frontend test runner; `npm run build` is the only frontend gate.
- CORS is permissive for local dev; production must configure allowed origins.
- Portal summary and detail contracts are verified for Bien'ici, ParuVendu, and Notaires (see
  ADR-0003, ADR-0004, ADR-0005); each source's endpoints, filters, detail extraction, and field
  inventories are documented in `docs/sources/`. Post-fetch criteria filtering remains authoritative.
- Detail enrichment is manual/out-of-band (`make enrich`); no scheduler/cron target is wired yet.
- Raw JSONL is append-only and grows without rotation; compaction is not implemented yet.
- Enrichment returns partial profiles where portals omit fields; some fields such as occupied-lot
  counts or fee-per-lot are not exposed by all sources.
- No authentication/authorization or rate limiting.
- Benchmarks are static constants; a market-data adapter would need a new port + ADR.
- No structured logging/metrics; add them behind adapters when needed.

---

## 11. Related Documents

- `docs/api/rest-contract.md`
- `docs/test-matrices/traceability-matrix.md`
- `docs/adr/0005-detail-enrichment-and-investment-profile.md`
- `docs/adr/template.md`
- Root `AGENTS.md`, `backend/AGENTS.md`, `.agents/rules/architecture.md`
