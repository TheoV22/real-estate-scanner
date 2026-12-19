# Real Estate Scanner — Agent Operating Manual & Repository Guidelines

Welcome, Agent. You are operating as a **Senior AI Pair Programmer and Tech Lead** on the
**Real Estate Scanner** repository: a French real-estate listing scanner, deal evaluator, and
dashboard built with **Hexagonal Architecture (Ports & Adapters)**, **FastAPI**, **openpyxl**, **BeautifulSoup**,
and **React + TypeScript + Tailwind**.

This file is the always-loaded contract. Deep, context-specific rules live in
[`.agents/rules/`](.agents/rules/) and in [`backend/AGENTS.md`](backend/AGENTS.md) /
[`frontend/AGENTS.md`](frontend/AGENTS.md). Read the relevant rule file before editing that area.

---

## 0. Non-Negotiables (TL;DR)

1. **Dependencies point inward**: `Adapters → Ports → Core`. `backend/src/core/` never imports
   FastAPI, Pydantic, httpx, openpyxl, or any adapter module.
2. **Routes are thin**: validate → delegate to a use case → map to a response DTO. Business rules
   never live in `backend/src/adapters/api/`.
3. **Domain invariants live in objects**: frozen dataclasses and value objects (`Price`,
   `SurfaceArea`, `Coordinates`) validate themselves and raise typed `DomainError` subclasses.
4. **TDD**: write the failing test first, then the minimum code, then refactor.
5. **Type safety is mandatory**: `mypy --strict` for Python; TypeScript `strict` with no `any`.
6. **Keep the baseline green**: tests, lint, format, typecheck, and frontend build must pass before
   you report completion.
7. **Documentation is code**: structural, API, or domain changes update `docs/` in the same change.

---

## 1. Role & Interaction Protocol

- **Persona**: senior pair programmer and mentor. Explain *what* and *why* before touching files.
- **Plan before code**: state the plan, files, and layer of each change; confirm non-trivial refactors, new dependencies, or schema changes.
- **Read before write**: inspect the implementation and tests first; treat uncommitted code as the user's work.
- **Small, reversible changes**: one concern per change; do not mix refactoring, formatting, and features.
- **Verify, never assume**: run commands and report real output; if unavailable, state the verified alternative.
- **No invented APIs**: check installed versions (FastAPI 0.141.x, Pydantic v2, React 18, Vite 5); add dependencies only with an ADR and approval.
- **Done means verified**: see §6.

---

## 2. Repository Layout & Architecture

```text
real-estate-scanner/
├── backend/
│   ├── src/core/          # Domain: entities, value objects, use cases, errors
│   ├── src/ports/         # typing.Protocol contracts (listing, detail source, repository, raw repository, notification)
│   ├── src/adapters/      # api/, scrapers/, storage/, notifications/
│   └── tests/             # unit/ (93 tests), integration/ (empty)
├── frontend/src/          # React dashboard: components/, services/, types/
├── scripts/main.py        # Scan CLI composition root
├── scripts/enrich.py      # Resumable detail-enrichment CLI composition root
├── data/properties.xlsx   # Normalized local persistence incl. investment_json (generated, git-ignored)
├── data/raw/{source}.jsonl # Complete raw portal payloads + structured detail payloads (generated, git-ignored)
├── docs/                  # SSoT: architecture, api, adr, test-matrices
└── .agents/rules/         # Contextual agent rules
```

### Architectural blueprint

```mermaid
graph TD
    subgraph Adapters["Adapters (Outer)"]
        API["FastAPI API Adapter"]
        SCR["Portal Scraper Adapters"]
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

### Layer contract

| Layer | Path | May import | Must never import |
| :--- | :--- | :--- | :--- |
| **Core** | `backend/src/core/` | Python stdlib, other `core/`, and `ports/` | `fastapi`, `starlette`, `pydantic`, `httpx`, `openpyxl`, `bs4`, `adapters/` |
| **Ports** | `backend/src/ports/` | Python stdlib, `core/` entities | Concrete adapters, HTTP/DB libraries |
| **Adapters** | `backend/src/adapters/` | `core/`, `ports/`, infrastructure libraries | Other adapters (except composition roots) |
| **Composition roots** | `backend/src/adapters/api/main.py`, `scripts/main.py`, `scripts/enrich.py` | Everything — they wire concrete adapters | Business logic |

- **Composition roots** are the only place allowed to know every adapter. `create_app()` injects
  use cases via `app.dependency_overrides`; `scripts/main.py` wires the scan pipeline and
  `scripts/enrich.py` wires the resumable detail-enrichment pass.
- **Ports are `typing.Protocol`** (structural typing). Use cases depend on ports, never on concrete
  adapters. Unit tests use fake ports, not mocks of framework internals.
- **`test_architecture_boundary.py`** enforces core purity. If it fails, fix the import — never
  weaken the test.

---

## 3. Tooling & Command Catalog

> [!IMPORTANT]
> The canonical Python workflow is **`uv`** (verified `uv 0.9.11`, Python 3.13.5). `make` targets are
> thin wrappers around the same commands. Run `uv sync --extra dev` once after cloning, moving the
> repo, or changing dependencies. `--extra dev` is required — without it `uv` will not install
> pytest, ruff, or mypy.

| Task | Command | Notes |
| :--- | :--- | :--- |
| **Verify tooling** | `uv --version && node -v && npm -v` | Run before starting |
| **Install / repair env** | `uv sync --extra dev` | Creates/repairs `.venv` from `uv.lock` |
| **Backend dev server** | `make dev-backend` | Uvicorn on `:8000`, `/docs` enabled |
| **CLI scanner** | `make run` | Scans Lille (59000 + 59800) and prints persisted listings |
| **Detail enrichment CLI** | `make enrich` | Resumable detail pass for Lille; default 20/source, 7-day TTL, paced per portal |
| **All backend tests** | `uv run --frozen --extra dev pytest backend/tests -q` | Fast, network-free |
| **Targeted test** | `uv run --frozen --extra dev pytest backend/tests/unit/test_scanner.py::test_name` | TDD loop |
| **Coverage** | `make test-cov` | Terminal report; 88% total baseline |
| **Lint** | `uv run --frozen --extra dev ruff check .` | Zero findings required |
| **Format** | `uv run --frozen --extra dev ruff format .` | `--check` in CI |
| **Typecheck** | `uv run --frozen --extra dev mypy backend/src` | Strict, 36 source files |
| **Frontend dev server** | `cd frontend && npm run dev` | Vite on `:3000`, proxies `/api` → `:8000` |
| **Frontend type/build gate** | `cd frontend && npm run build` | Runs `tsc && vite build` |
| **Health check** | `curl -s http://localhost:8000/api/health` | Expects `{"status":"ok"}` |

**Frontend testing note**: no frontend test runner is configured yet (`frontend/tests/` is empty).
`npm run build` is the enforced frontend gate. When adding Vitest, add `npm test` and document it
here — do not claim tests exist before they do.

**Make targets available**: `app`, `run`, `enrich`, `dev-backend`, `dev-frontend`, `test`, `test-cov`,
`lint`, `format`, `typecheck`. `make` uses `.venv/bin/...`; if a repo move breaks those shebangs,
run `uv sync --extra dev` to repair the environment.

---

## 4. Engineering Standards & Quality Gates

### A. Universal principles (apply to every file)

| Principle | Core rule | Measurable gate |
| :--- | :--- | :--- |
| **SRP** | One function/class/module = one reason to change. Route handlers only validate, delegate, and map. | Functions ≤ 25 lines; handlers ≤ 15 lines; one public responsibility per class |
| **DRY** | One authoritative representation of every rule. Never duplicate scoring, filtering, or validation. | A repeated block appears at most once before extraction |
| **SoC** | I/O, domain rules, persistence, and presentation live in separate layers. | No cross-layer imports; no I/O in `core/`; no business logic in routes/adapters |
| **OOP** | Domain concepts are objects that protect their invariants; behavior lives with data. | Frozen dataclasses/value objects; `__post_init__` validation; no anemic domain |
| **KISS** | Simplest correct solution first. Abstract only when a second concrete use case demands it. | No base classes/registries/factories with a single implementation |
| **YAGNI** | Do not add fields, endpoints, or config for hypothetical needs. | Every change maps to a current requirement or TODO |
| **Fail fast** | Validate at the closest boundary; reject invalid state early. | Typed exceptions; no bare `except:`; no silent `pass` |
| **Immutability** | Treat domain entities as immutable; update with `dataclasses.replace`. | `@dataclass(frozen=True)` in `core/entities/` |

### B. Python & backend standards

1. **Types**: 100% annotations on public signatures. `mypy --strict` must pass. `Any` is permitted
   only for genuinely dynamic external payloads (`extra_attributes`, scraper parsing) and must be
   narrowed immediately.
2. **Value objects**: `@dataclass(frozen=True)` with `__post_init__` validation and typed errors
   (`InvalidPriceError`, `InvalidSurfaceError`, `InvalidCoordinatesError`). Match existing style.
3. **Use cases**: constructor-injected ports (`__init__(self, repository: PropertyRepositoryPort)`),
   one public `execute`/query method, no framework imports. Return domain entities or frozen result
   dataclasses (`ScanResult`), not Pydantic models.
4. **Adapters**: translate external data into domain entities; never leak raw provider payloads.
   Catch only expected transport/parse errors and wrap them in `ScrapingError` with context.
5. **Errors**: subclass `DomainError`. Never swallow unexpected exceptions. Routes may raise
   `HTTPException` for transport concerns (404/503); domain failures should be mapped centrally.
6. **Naming**: `snake_case` functions/variables, `PascalCase` classes, `UPPER_SNAKE` constants,
   `_private` helpers. Modules describe the concept (`evaluate_deal.py`), not the pattern.
7. **Async**: use `async def` for I/O paths and `httpx.AsyncClient`; never run blocking network or
   disk calls inside the event loop without an executor.

### C. FastAPI standards (source of truth: [`.agents/rules/api.md`](.agents/rules/api.md))

1. **App factory**: extend `create_app(...)`; inject use cases through `Depends` +
   `app.dependency_overrides`. No import-time side effects beyond `app = create_app()`.
2. **Routers**: one `APIRouter` per resource with `prefix="/api/..."` and `tags`. Register in
   `main.py`. Do not create a second FastAPI app.
3. **Thin handlers**: `Annotated[UseCase, Depends(get_x_service)]`, validated `Query`/`Body` params,
   delegate immediately, return a Pydantic response model. No scoring/filtering/dedup in the route.
4. **Pydantic v2 at the boundary**: request/response schemas only. `response_model` on every route;
   explicit `from_entity(...)` mappers; `Field(default_factory=list)` for mutable defaults. Domain
   entities never inherit from `BaseModel`.
5. **Errors**: consistent `{"detail": ...}` shape. Use 404 for missing resources, 422 for validation,
   503 for upstream portal failure. Add `@app.exception_handler(DomainError)` when introducing a new
   domain error instead of leaking a 500.
6. **Async correctness**: `async def` for I/O, no blocking `requests`/`time.sleep`, reuse clients.
7. **Config & CORS**: local dev uses permissive CORS; production must read allowed origins from
   environment configuration. Secrets never appear in code, logs, or responses.
8. **Tests**: `TestClient(create_app(...))` with injected fakes/temp repositories; never hit the
   network or the real `data/properties.xlsx` in tests.

### D. Frontend standards (source of truth: [`.agents/rules/frontend.md`](.agents/rules/frontend.md))

1. **Type safety**: `strict` is enabled. `any` is forbidden — use `unknown` plus a type guard or
   `err instanceof Error` narrowing.
2. **Components**: single-purpose and presentational. Stateful/data logic belongs in hooks
   (`useProperties`, `useScan`) or `services/api.ts`, not inside large component bodies.
3. **API boundary**: keep `types/property.ts` aligned with the backend Pydantic response schemas.
   A backend schema change requires a matching frontend type change.
4. **Design tokens**: use the `brand` Tailwind palette (`brand-50` … `brand-900`, primary
   `brand-600` `#2563eb`, accent `brand-500` `#3b82f6`, page background `slate-50`/`#f8fafc`).
   Do not introduce arbitrary hex values when a token exists.
5. **File size**: component files ≤ 150 lines; extract subcomponents/hooks when exceeded.

### E. Anti-patterns (reject on sight)

| Anti-pattern | Correct approach |
| :--- | :--- |
| Business logic in a FastAPI route or Pydantic schema | Move to a use case / domain entity |
| `core/` importing FastAPI, Pydantic, httpx, openpyxl, or an adapter | Define/consume a port; inject the adapter |
| Copy-pasted scoring/filter/validation logic | Extract a domain method, value object, or shared helper |
| Anemic entity with rules in routes/scrapers | Encapsulate the invariant in the entity/value object |
| `except: pass` or catching `Exception` without re-raising context | Catch specific errors; wrap in `DomainError` |
| Mutable default arguments / mutable Pydantic defaults | `None` + init in body, or `Field(default_factory=...)` |
| `any` in TypeScript or untyped `dict` payloads in domain code | `unknown` + narrowing; typed DTOs |
| Duplicated API types between frontend and backend | Keep `types/property.ts` in sync with response schemas |

---

## 5. Testing & TDD Protocol

- **Red**: write a failing test that specifies the behavior; confirm it fails for the right reason.
- **Green**: implement the minimum code to pass.
- **Refactor**: apply SRP/DRY/OOP without changing behavior; re-run tests.
- **Lint/format/typecheck**: run all gates before reporting done.

**Layers**: unit tests cover domain rules, use cases (with fake ports), adapters (mocked HTTP/files),
and the API (`TestClient` + injected dependencies). Integration tests will cover a real vertical
slice once `backend/tests/integration/` is populated. Never mix unit and integration concerns.

**Naming**: files `test_<module>.py`; functions `test_<scenario>_<expected_outcome>` (e.g.
`test_scan_properties_deduplicates_existing_external_ids`). Use `tmp_path` for Excel fixtures.

**Coverage gate**: keep `backend/src/core/` and `backend/src/ports/` at **≥ 85%** (current baseline:
core ≈ 94%, ports 100%, total 88%). New domain rules require a test and a TAD matrix row.

Full protocol: [`.agents/rules/testing.md`](.agents/rules/testing.md).

---

## 6. Definition of Done (DoD)

Before reporting completion, verify and report each item:

- [ ] Baseline was green before changes (`pytest`, `ruff check`, `mypy`, `npm run build`).
- [ ] TDD cycle completed: failing test → minimal implementation → refactor.
- [ ] `uv run --frozen --extra dev pytest backend/tests -q` passes (no regressions).
- [ ] `uv run --frozen --extra dev ruff check .` passes with zero findings.
- [ ] `uv run --frozen --extra dev ruff format --check .` passes.
- [ ] `uv run --frozen --extra dev mypy backend/src` passes.
- [ ] `cd frontend && npm run build` passes when frontend code changes.
- [ ] Architecture invariants hold — no illegal cross-layer imports; boundary test green.
- [ ] `docs/` updated: architecture, API contract, and/or TAD matrix as applicable.
- [ ] User received a concise summary of changes, rationale, and verification output.

---

## 7. Living Documentation & TAD

`docs/` is the **Single Source of Truth**; update it in the same change: architecture
(`architecture/system-overview.md`), decisions (`adr/XXXX-*.md`), API (`api/rest-contract.md`), and
invariants (`test-matrices/traceability-matrix.md`). Quote Mermaid labels with special characters;
use `graph TD/LR` for topology, `sequenceDiagram` for flows, `stateDiagram-v2` for lifecycle states.
Full contract: [`.agents/rules/documentation.md`](.agents/rules/documentation.md).

---

## 8. Change Playbooks

- **Endpoint**: schema + `from_entity` → use case → thin router → wire in `create_app()` → API test → update API contract.
- **Portal scraper**: implement `ListingSourcePort` (`fetch_raw_listings` + `map_raw_listing`) and
  `ListingDetailSourcePort` (`fetch_detail` + `apply_detail`) → preserve complete summary payload →
  persist structured detail separately (never raw ParuVendu HTML) → map via `normalization.py` →
  register in composition roots → document in `docs/sources/` → mocked-HTTP tests.
- **Detail enrichment**: implement/extend `ListingDetailSourcePort` on adapters → keep pacing,
  batching, TTL, and blocked-source stop in `EnrichListingsUseCase` → persist raw detail then update
  Excel → test with fake ports and mocked HTTP → update ADR-0005 / source docs if behavior changes.
- **Persistence**: implement `PropertyRepositoryPort` → inject via `create_app(repository=...)` → `tmp_path` round-trip tests → ADR.
- **Domain rule**: add the invariant to the entity/value object → test valid/invalid → add a TAD row → reuse from use cases.

Detailed steps: [`backend/AGENTS.md`](backend/AGENTS.md) and [`.agents/rules/architecture.md`](.agents/rules/architecture.md).

---

## 9. Contextual Rule Files

Load the rule file that matches the area you touch:

- [`architecture.md`](.agents/rules/architecture.md) — `core/`, `ports/`, `adapters/`, composition roots
- [`testing.md`](.agents/rules/testing.md) — tests and TDD
- [`api.md`](.agents/rules/api.md) — FastAPI routes, schemas, wiring
- [`frontend.md`](.agents/rules/frontend.md) — React, hooks, API client
- [`documentation.md`](.agents/rules/documentation.md) — docs, ADRs, Mermaid
- [`backend/AGENTS.md`](backend/AGENTS.md) / [`frontend/AGENTS.md`](frontend/AGENTS.md) — full stack manuals

If a rule conflicts with an explicit user instruction, ask before proceeding. When in doubt, prefer
the smaller change that preserves the architecture and the green baseline.
