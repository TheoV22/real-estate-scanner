# Real Estate Scanner — French Property Listing Scanner & Dashboard

An automated French real estate scanner and dashboard built with **Hexagonal (Ports & Adapters) Architecture**, **FastAPI**, **openpyxl**, **BeautifulSoup**, and **React + Tailwind CSS**. It exposes only raw-source data and directly derived facts (e.g. price per m²) — no static benchmarks or estimated yields.

---

## 🏗️ Architectural Topology (Hexagonal)

```mermaid
graph TD
    subgraph Frontend["Frontend (React + Tailwind + Vite)"]
        UI["Dashboard & Filter Controls"]
    end

    subgraph Adapters["Infrastructure Adapters (backend/src/adapters)"]
        A_Scrap["Portal Scrapers (Bien'ici, ParuVendu, Notaires)"]
        A_Excel["Excel Storage Adapter (openpyxl)"]
        A_Raw["JSONL Raw Payload Store"]
        A_API["FastAPI REST Controller"]
    end

    subgraph Ports["Ports (backend/src/ports)"]
        P_Source["ListingSourcePort (Protocol)"]
        P_Detail["ListingDetailSourcePort (Protocol)"]
        P_Repo["PropertyRepositoryPort (Protocol)"]
        P_Raw["RawListingRepositoryPort (Protocol)"]
    end

    subgraph Core["Core Domain (backend/src/core)"]
        C_Entities["Property + InvestmentProfile + RawListing Entities"]
        C_Scan["ScanListingsUseCase"]
        C_Enrich["EnrichListingsUseCase"]
        C_EnrichProp["EnrichPropertyUseCase"]
        C_Get["GetPropertiesUseCase"]
    end

    CLI["Enrich CLI (make enrich)"] --> C_Enrich
    UI --> A_API
    A_API --> C_Scan
    A_API --> C_Get
    A_API --> C_EnrichProp
    A_Scrap -.-> P_Source
    A_Scrap -.-> P_Detail
    A_Excel -.-> P_Repo
    A_Raw -.-> P_Raw
    C_Scan --> P_Source
    C_Scan --> P_Repo
    C_Scan --> P_Raw
    C_Enrich --> P_Detail
    C_Enrich --> P_Repo
    C_Enrich --> P_Raw
    C_EnrichProp --> P_Detail
    C_EnrichProp --> P_Repo
    C_EnrichProp --> P_Raw
    C_Get --> P_Repo
```

---

## ✨ Features

- **Portal Scrapers (Bien'ici, ParuVendu, Notaires)**: Extract live French property listings from three verified sources (see [ADR-0003](docs/adr/0003-portal-sources-rework.md), [ADR-0004](docs/adr/0004-raw-capture-and-slim-api.md), and [ADR-0005](docs/adr/0005-detail-enrichment-and-investment-profile.md)). Each adapter preserves the complete raw portal payload before normalization; per-source endpoints, filters, detail enrichment, and field inventories live in [`docs/sources/`](docs/sources/README.md). Portal failures are logged and skipped; no mock or fabricated listings are ever persisted, and every listing is post-filtered to the requested criteria.
- **Resumable Investment Enrichment**: A polite detail-page pass (`make enrich` / `scripts/enrich.py`) enriches persisted listings with copropriété, fees, price history, energy diagnostics, structure, amenities, and contact data. It uses bounded batches (default 20/source/run), a 7-day freshness TTL, per-source delays (Bien'ici 0.5 s, ParuVendu 3 s, Notaires 10 s), and stops a source on captcha/throttling while keeping prior progress. ParuVendu detail pages are stored as compact structured JSON, never raw HTML. A single property can also be enriched on demand from the dashboard (`POST /api/properties/{id}/enrich`).
- **Persistent Stores**: Normalized listings (including a JSON `InvestmentProfile`) are deduplicated and persisted in `data/properties.xlsx` (in-place detail updates and export support included); complete raw summary payloads and structured detail payloads are appended to `data/raw/{source}.jsonl`.
- **FastAPI REST API**: Endpoints for querying slim list summaries (`/api/properties`), reading full details (`/api/properties/{id}`), on-demand detail enrichment (`/api/properties/{id}/enrich`), triggering live scans (`/api/scan`), and exporting spreadsheets (`/api/properties/export/excel`).
- **Interactive UI (React + Tailwind)**: Lille-focused dashboard (postal codes `59000` + `59800`) featuring price/budget filters, scan triggers, and a detail modal with investment intelligence sections and on-demand enrichment.

---

## 🚀 Quickstart

### 0. Install Dependencies
```bash
uv sync --extra dev
```

### 1. Run the CLI Scanner
```bash
make run
```

### 2. Enrich Persisted Listings from Detail Pages
```bash
make enrich
# Default: Lille (59000, 59800), batch limit 20/source, 7-day TTL.
# Flags are documented in scripts/enrich.py (--batch-limit, --ttl-days, --city, --postal-codes).
```

### 3. Start the Backend API
```bash
make dev-backend
# API docs available at http://localhost:8000/docs
```

### 4. Start the Frontend Dashboard
```bash
cd frontend
npm run dev
# Dashboard accessible at http://localhost:3000
```

---

## 🧪 Quality Gates & Testing

```bash
# Run unit & boundary tests with coverage
make test-cov

# Run linter & formatter
make lint
make format

# Run strict type checking
make typecheck
```

---

## 📚 Documentation & Agent Rules

- [`AGENTS.md`](AGENTS.md) — root operating manual (architecture, standards, DoD)
- [`backend/AGENTS.md`](backend/AGENTS.md) — FastAPI + hexagonal backend guide
- [`frontend/AGENTS.md`](frontend/AGENTS.md) — React/TypeScript/Tailwind guide
- [`.agents/rules/`](.agents/rules/) — contextual rules (architecture, testing, API, frontend, docs)
- [`docs/`](docs/README.md) — living architecture, API contract, ADRs, and TAD matrix
