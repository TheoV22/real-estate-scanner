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
    UI --> API["FastAPI API (:8000)"]
    CLI --> Core["Domain / Use Cases"]
    API --> Core
    Core --> Portals["French Portals<br/>Bien'ici, ParuVendu, Notaires"]
    Core --> Store["Excel Workbook<br/>data/properties.xlsx"]
    Core --> Alerts["In-Memory Deal Alerts"]
```

External portals are accessed through `ListingSourcePort` adapters. There is no database and no
authentication layer today; the Excel workbook is the system of record.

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
            SCR["Scraper adapters"]
            XLS["ExcelPropertyRepository"]
            NOTIF["InMemoryNotificationAdapter"]
        end
        subgraph Ports["Ports"]
            P1["ListingSourcePort"]
            P2["PropertyRepositoryPort"]
            P3["NotificationPort"]
        end
        subgraph Core["Core"]
            SCAN["ScanListingsUseCase"]
            EVAL["EvaluateDealUseCase"]
            GET["GetPropertiesUseCase"]
            ENT["PropertyEntity + Value Objects"]
        end
    end

    APP --> SVC
    SVC --> API
    API --> SCAN
    API --> GET
    SCR -. "implements" .-> P1
    XLS -. "implements" .-> P2
    NOTIF -. "implements" .-> P3
    SCAN --> P1
    SCAN --> P2
    SCAN --> P3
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

| Adapter | Source | Live contract | Notes |
| :--- | :--- | :--- | :--- |
| `BienIciAdapter` | `bienici` | `suggest.json` → `realEstateAds.json` with `zoneIdsByTypes` | Resolves postal code to a city zone, skips `programme` ads and unsupported `adType` values |
| `ParuVenduAdapter` | `paruvendu` | Server-rendered list cards at `?lo={postal_code}&p={page}` | HTML parsed with BeautifulSoup; list-only (no detail fetches); department guard + authoritative post-filter |
| `NotairesAdapter` | `notaires` | `immobilier.notaires.fr` public JSON API | Resolves postal code to localite id, requests `APP,MAI,IMM` sales, skips rows without surface |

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

    PropertyEntity --> Price
    PropertyEntity --> SurfaceArea
    PropertyEntity --> Coordinates
    PropertyEntity --> ValuationEntity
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
    participant Repo as "PropertyRepositoryPort"
    participant Eval as "EvaluateDealUseCase"
    participant Notify as "NotificationPort"

    Client->>Scan: execute(ScanFilter)
    Scan->>Scan: expand postal codes into one target per code
    loop each location target × source
        Scan->>Sources: fetch_listings(target)
        alt source failure
            Sources-->>Scan: ScrapingError (logged and skipped)
        else source success
            Sources-->>Scan: normalized PropertyEntity list
        end
    end
    Scan->>Scan: discard listings outside requested postal codes
    Scan->>Repo: get_existing_ids()
    Repo-->>Scan: set[external_id]
    loop new listings only
        Scan->>Eval: execute(property)
        Eval-->>Scan: property + ValuationEntity
    end
    Scan->>Repo: save_properties(new_items)
    Scan->>Notify: send_deal_alert(attractive)
    Scan-->>Client: ScanResult(scanned, new, duplicates, high_yield)
```

---

## 8. Runtime & Persistence

| Component | Address / Path | Notes |
| :--- | :--- | :--- |
| FastAPI | `http://localhost:8000` | OpenAPI at `/docs`, health at `/api/health` |
| React dev server | `http://localhost:3000` | Vite proxy `/api` → `:8000` |
| Excel store | `data/properties.xlsx` | Created on first use; header styled by adapter |
| Benchmark data | `EvaluateDealUseCase` constants | Static city price/rent map |

`data/properties.xlsx` is generated and git-ignored; the adapter recreates it with the current
`EXCEL_COLUMNS` header on first use. The dashboard is specialised to Lille via
`frontend/src/config/location.ts` (`59000` + `59800`); the backend stays location-agnostic.

Excel columns are defined by `EXCEL_COLUMNS` in `ExcelPropertyRepository`. Changing the schema
requires a round-trip test update and an ADR/migration note.

---

## 9. Known Gaps / Next Steps

- `backend/tests/integration/` is empty — add a real vertical slice (scan → Excel → API).
- No frontend test runner; `npm run build` is the only frontend gate.
- CORS is permissive for local dev; production must configure allowed origins.
- Portal search contracts are verified for Bien'ici, ParuVendu, and Notaires (see ADR-0003);
  post-fetch postal filtering remains authoritative and covers any portal-side drift.
- Copropriété enrichment (occupied lots, charges per lot, annual taxes/procedures from detail
  pages) is deferred to a separate change; only text-derived copro signals are captured today.
- No authentication/authorization or rate limiting.
- Benchmarks are static constants; a market-data adapter would need a new port + ADR.
- No structured logging/metrics; add them behind adapters when needed.

---

## 10. Related Documents

- `docs/api/rest-contract.md`
- `docs/test-matrices/traceability-matrix.md`
- `docs/adr/template.md`
- Root `AGENTS.md`, `backend/AGENTS.md`, `.agents/rules/architecture.md`
