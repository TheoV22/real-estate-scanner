# Architecture Invariants & Boundary Rules

This backend follows **Hexagonal Architecture (Ports & Adapters)**. These rules are absolute; the
executable guard is `backend/tests/unit/test_architecture_boundary.py`.

---

## 1. Dependency Direction

```text
Adapters (HTTP / scrapers / Excel / notifications) ──► Ports (Protocols) ◄── Core (domain + use cases)
```

- **Core** (`backend/src/core/`) knows nothing about adapters, HTTP, Pydantic, httpx, openpyxl, or
  the filesystem/network.
- **Ports** (`backend/src/ports/`) declare contracts only (`typing.Protocol`); no implementation.
- **Adapters** (`backend/src/adapters/`) implement ports and translate external data into domain
  entities. They contain no business rules.
- **Composition roots** (`backend/src/adapters/api/main.py`, `scripts/main.py`, `scripts/enrich.py`)
  are the only places allowed to import every adapter; they wire dependencies and contain no domain
  logic.

### Component topology

```mermaid
graph TD
    subgraph Adapters["Adapters (Outer)"]
        API["FastAPI API Adapter"]
        SCR["Scraper Adapters"]
        XLS["Excel Repository Adapter"]
        RAW["JSONL Raw Repository Adapter"]
        NOTIF["In-Memory Notification Adapter"]
    end

    subgraph Ports["Ports (Contracts)"]
        P1["«Protocol» ListingSourcePort"]
        P2["«Protocol» PropertyRepositoryPort"]
        P4["«Protocol» RawListingRepositoryPort"]
        P3["«Protocol» NotificationPort"]
        P5["«Protocol» ListingDetailSourcePort"]
    end

    subgraph Core["Core (Domain)"]
        UC1["ScanListingsUseCase"]
        UC4["EnrichListingsUseCase"]
        UC2["EvaluateDealUseCase"]
        UC3["GetPropertiesUseCase"]
        ENT["PropertyEntity + InvestmentProfile<br/>RawListing + Value Objects"]
    end

    API --> UC1
    API --> UC3
    SCR -. "implements" .-> P1
    SCR -. "implements" .-> P5
    XLS -. "implements" .-> P2
    RAW -. "implements" .-> P4
    NOTIF -. "implements" .-> P3
    UC1 --> P1
    UC1 --> P2
    UC1 --> P4
    UC1 --> P3
    UC4 --> P5
    UC4 --> P2
    UC4 --> P4
    UC1 --> UC2
    UC2 --> ENT
    UC3 --> P2
```

---

## 2. Forbidden Imports

| Source | May not import | Why |
| :--- | :--- | :--- |
| `backend/src/core/` | `fastapi`, `starlette`, `pydantic`, `httpx`, `requests`, `openpyxl`, `pandas`, `sqlalchemy`, `bs4`, `playwright`, `backend.src.adapters.*` | Domain purity; core must stay framework/infrastructure-free |
| `backend/src/ports/` | `backend.src.adapters.*`, concrete drivers | Contracts must not know implementations |
| `backend/src/adapters/<pkg>` | `backend.src.adapters.<other_pkg>` | Adapters coordinate through core use cases, not each other |
| Anywhere | `except:` / `except Exception: pass` | Silent failure hides defects |
| `core/` | Pydantic `BaseModel` inheritance | Domain entities are plain frozen dataclasses |

> The only exceptions are composition roots (`api/main.py`, `scripts/main.py`, `scripts/enrich.py`)
> and test modules.

---

## 3. Port Contracts

- Use `typing.Protocol` with `@runtime_checkable`; methods are `async` when the implementation does
  I/O.
- Ports may import core entities for signatures. They must not import adapters.
- Avoid `object` for domain parameters. `ListingSourcePort.fetch_raw_listings(scan_filter: ScanFilter)`
  uses the core `ScanFilter` (imported under `TYPE_CHECKING` to avoid a runtime cycle) and
  `map_raw_listing(raw)` projects to `PropertyEntity | None`.
- Adding/removing a port method requires updating **all** adapters and their tests in the same change.

| Port | Responsibility | Implementations |
| :--- | :--- | :--- |
| `ListingSourcePort` | Fetch complete raw listings + map to entities | `BienIciAdapter`, `ParuVenduAdapter`, `NotairesAdapter` |
| `ListingDetailSourcePort` | Fetch one structured detail payload + merge into an entity | `BienIciAdapter`, `ParuVenduAdapter`, `NotairesAdapter` |
| `RawListingRepositoryPort` | Persist/read complete raw summary + structured detail payloads | `JsonlRawListingRepository` |
| `PropertyRepositoryPort` | Dedup, persist, query properties | `ExcelPropertyRepository` |
| `NotificationPort` | Publish attractive-deal alerts | `InMemoryNotificationAdapter` |

---

## 4. Adding a New External Dependency — Required Protocol

1. Define a Port in `backend/src/ports/` (Protocol + typed signatures).
2. Implement the adapter in `backend/src/adapters/` (translate to `PropertyEntity`; wrap expected
   failures in `ScrapingError`).
3. Inject the adapter into the use case constructor from the composition root — never construct it
   inside the use case.
4. Unit-test with a fake port; integration-test the real adapter against fixtures/mocked HTTP.
5. Record the boundary in `docs/architecture/system-overview.md`; add an ADR for a new dependency.

---

## 5. Structural Change Checklist

Before adding or moving a module:

- [ ] Assigned to the correct layer (`core/`, `ports/`, `adapters/`).
- [ ] Imports only from permitted layers; no framework imports in `core/`.
- [ ] Every new integration is behind a Port.
- [ ] Domain models remain `@dataclass(frozen=True)` with encapsulated invariants.
- [ ] Composition-root wiring updated (`create_app()`, `scripts/main.py`, and/or `scripts/enrich.py`).
- [ ] `test_architecture_boundary.py` passes unchanged.
- [ ] Architecture docs/ADR updated.

---

## 6. Request Lifecycle — Reference

```mermaid
sequenceDiagram
    autonumber
    actor Client as "React Dashboard"
    participant Router as "FastAPI Router (Adapter)"
    participant UseCase as "Use Case (Core)"
    participant Port as "PropertyRepositoryPort"
    participant Excel as "ExcelPropertyRepository"

    Client->>Router: HTTP request
    Router->>Router: Validate schema / query params
    Router->>UseCase: list_properties(filters)
    UseCase->>Port: list_properties(...)
    Port-->>Excel: resolved concrete adapter
    Excel-->>UseCase: list[PropertyEntity]
    UseCase-->>Router: list[PropertyEntity]
    Router->>Router: map to PropertyResponseSchema
    Router-->>Client: JSON response
```

## 7. Scan Lifecycle — Reference

```mermaid
sequenceDiagram
    autonumber
    actor Client as "Dashboard / CLI"
    participant Scan as "ScanListingsUseCase"
    participant Source as "ListingSourcePort"
    participant RawRepo as "RawListingRepositoryPort"
    participant Eval as "EvaluateDealUseCase"
    participant Repo as "PropertyRepositoryPort"
    participant Notify as "NotificationPort"

    Client->>Scan: execute(ScanFilter)
    Scan->>Source: fetch_raw_listings(criteria)
    Source-->>Scan: list[RawListing]
    Scan->>RawRepo: save_raw_listings(raw) (best-effort)
    loop each raw record
        Scan->>Source: map_raw_listing(raw)
        Source-->>Scan: PropertyEntity | None
    end
    Scan->>Scan: apply matches_listing gate
    Scan->>Repo: get_existing_ids()
    Repo-->>Scan: set[external_id]
    loop each new listing
        Scan->>Eval: execute(property)
        Eval-->>Scan: property + ValuationEntity
    end
    Scan->>Repo: save_properties(new_items)
    Scan->>Notify: send_deal_alert(attractive deals)
    Scan-->>Client: ScanResult
```

## 8. Detail Enrichment Lifecycle — Reference

```mermaid
sequenceDiagram
    autonumber
    actor Operator as "CLI Operator (make enrich)"
    participant Enrich as "EnrichListingsUseCase"
    participant Detail as "ListingDetailSourcePort"
    participant RawRepo as "RawListingRepositoryPort"
    participant Repo as "PropertyRepositoryPort"

    Operator->>Enrich: execute(ScanFilter, batch_limit)
    Enrich->>Repo: list_properties()
    loop each detail source
        Enrich->>RawRepo: get_raw_listing(source, external_id)
        alt fresh / out of scope
            Enrich->>Enrich: skip
        else stale and in scope
            Enrich->>Detail: fetch_detail(raw)
            Detail-->>Enrich: RawListing + structured detail_payload
            Enrich->>RawRepo: save_raw_listings([raw_detail])
            Enrich->>Detail: apply_detail(raw_detail, entity)
            Enrich->>Repo: update_properties([enriched])
        end
        Note over Enrich: delay between actual requests; stop source on PortalBlockedError
    end
    Enrich-->>Operator: EnrichmentResult
```
