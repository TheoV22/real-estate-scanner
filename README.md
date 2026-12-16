# Real Estate Scanner — French Deal Finder & Evaluator

An automated French real estate scanner and deal evaluator built with **Hexagonal (Ports & Adapters) Architecture**, **FastAPI**, **openpyxl**, **BeautifulSoup**, and **React + Tailwind CSS**.

---

## 🏗️ Architectural Topology (Hexagonal)

```mermaid
graph TD
    subgraph Frontend["Frontend (React + Tailwind + Vite)"]
        UI["Dashboard & Filter Controls"]
    end

    subgraph Adapters["Infrastructure Adapters (backend/src/adapters)"]
        A_Scrap["Portal Scrapers (Bien'ici, ParuVendu, Notaires)"]
        A_DB["Excel Storage Adapter (openpyxl)"]
        A_API["FastAPI REST Controller"]
        A_Notify["In-Memory Deal Alert Adapter"]
    end

    subgraph Ports["Ports (backend/src/ports)"]
        P_Source["ListingSourcePort (Protocol)"]
        P_Repo["PropertyRepositoryPort (Protocol)"]
        P_Notify["NotificationPort (Protocol)"]
    end

    subgraph Core["Core Domain (backend/src/core)"]
        C_Entities["Property & Valuation Entities"]
        C_Scan["ScanListingsUseCase"]
        C_Eval["EvaluateDealUseCase"]
        C_Get["GetPropertiesUseCase"]
    end

    UI --> A_API
    A_API --> C_Scan
    A_API --> C_Get
    A_Scrap -.-> P_Source
    A_DB -.-> P_Repo
    A_Notify -.-> P_Notify
    C_Scan --> P_Source
    C_Scan --> P_Repo
    C_Scan --> P_Notify
    C_Scan --> C_Eval
    C_Eval --> C_Entities
```

---

## ✨ Features

- **Portal Scrapers (Bien'ici, ParuVendu, Notaires)**: Extract live French property listings from three verified sources (see [ADR-0003](docs/adr/0003-portal-sources-rework.md)). Portal failures are logged and skipped; no mock or fabricated listings are ever persisted, and every listing is post-filtered to the requested postal codes.
- **Deal Valuation Engine**: Calculates price per m², compares against regional market benchmarks (Paris, Lyon, Marseille, Bordeaux, Lille, Nice, etc.), and computes gross rental yield.
- **Persistent Excel Database**: Local persistence in `data/properties.xlsx` with automatic deduplication, header styling, and export support.
- **FastAPI REST API**: Endpoints for querying (`/api/properties`), triggering live scans (`/api/scan`), and exporting spreadsheets (`/api/properties/export/excel`).
- **Interactive UI (React + Tailwind)**: Lille-focused dashboard (postal codes `59000` + `59800`) featuring deal badges, gross yield indicators, scan triggers, and detail modal inspections.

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

### 2. Start the Backend API
```bash
make dev-backend
# API docs available at http://localhost:8000/docs
```

### 3. Start the Frontend Dashboard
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
