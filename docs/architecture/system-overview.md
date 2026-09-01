# Real Estate Scanner — System Architecture Overview

## 1. System Purpose
The Real Estate Scanner periodically scrapes, normalizes, analyzes, and scores property listings across multiple real estate portals to identify high-yield investment opportunities and undervalued deals in real time.

---

## 2. Hexagonal Architecture Topology

```mermaid
graph TD
    subgraph ExternalSources["External Data Sources"]
        S1["ImmoWeb Scraper"]
        S2["Zimmo Scraper"]
        S3["Other Portals"]
    end

    subgraph Adapters["Infrastructure Adapters"]
        A_Scrap["Portal Scraper Adapters"]
        A_DB["SQLAlchemy / SQLite Storage Adapter"]
        A_API["FastAPI REST Router"]
        A_Notify["Notification Publisher (Telegram / Email)"]
    end

    subgraph Ports["Ports (Interface Layer)"]
        P_Source["«Protocol» ListingSourcePort"]
        P_Repo["«Protocol» PropertyRepositoryPort"]
        P_Notify["«Protocol» NotificationPort"]
    end

    subgraph Core["Core Domain Layer"]
        UC_Scan["ScanListingsUseCase"]
        UC_Eval["EvaluateDealUseCase"]
        E_Prop["Property & Valuation Entities"]
    end

    S1 --> A_Scrap
    S2 --> A_Scrap
    S3 --> A_Scrap

    A_Scrap -. "implements" .-> P_Source
    A_DB -. "implements" .-> P_Repo
    A_Notify -. "implements" .-> P_Notify

    A_API --> UC_Scan
    A_API --> UC_Eval

    UC_Scan --> E_Prop
    UC_Scan --> P_Source
    UC_Scan --> P_Repo
    UC_Scan --> P_Notify
    UC_Eval --> E_Prop
```

---

## 3. Data Flow & Processing Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor Scheduler as "Cron / Scanner Trigger"
    participant Scanner as "ScanListingsUseCase (Core)"
    participant ScraperPort as "ListingSourcePort"
    participant ScraperAdapter as "ImmoWebAdapter (Adapter)"
    participant RepoPort as "PropertyRepositoryPort"
    participant NotifierPort as "NotificationPort"

    Scheduler->>Scanner: execute()
    Scanner->>ScraperPort: fetch_latest_listings()
    ScraperPort->>ScraperAdapter: extract()
    ScraperAdapter-->>Scanner: List[RawListingDTO]
    Scanner->>Scanner: Convert to Property Domain Entities & Calculate Scores
    Scanner->>RepoPort: save_new_properties(properties)
    Scanner->>NotifierPort: publish_high_yield_alerts(high_yield_deals)
    Scanner-->>Scheduler: ScanSummary(new_found, deals_detected)
```

---

## 4. Layer Invariants & Non-Negotiables
- **Core Purity**: Zero third-party web frameworks, scraping libraries, or ORM dependencies in `backend/src/core/`.
- **Interface Contracts**: All I/O operations are abstracted behind `typing.Protocol` classes in `backend/src/ports/`.
- **Immutability**: Domain models and value objects use frozen dataclasses.
