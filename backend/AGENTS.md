# Backend Agent Manual — FastAPI + Hexagonal Architecture

Scope: `backend/`, `scripts/`, `pyproject.toml`, `Makefile`, `data/properties.xlsx`.
Read the root [`AGENTS.md`](../AGENTS.md) first. This file adds backend-specific rules; it does not
replace the root contract.

---

## 1. Stack & Commands

- **Python**: `>=3.12` (local `.python-version` = 3.13; `uv` resolves 3.13.5).
- **Runtime**: FastAPI 0.141.x, Pydantic v2, httpx, openpyxl, beautifulsoup4, uvicorn.
- **Tooling**: uv 0.9.x, pytest 9, pytest-asyncio, pytest-cov, ruff 0.16, mypy 2.3 (strict).

> [!IMPORTANT]
> Always install dev extras. `uv run pytest` without `--extra dev` may fall back to a system pytest
> that lacks project dependencies. Run `uv sync --extra dev` once, then use `--frozen --extra dev`.

| Task | Command |
| :--- | :--- |
| Install / repair env | `uv sync --extra dev` |
| Dev server | `make dev-backend` (`uvicorn ... --reload --port 8000`) |
| CLI scanner | `make run` |
| Detail enrichment CLI | `make enrich` |
| All tests | `uv run --frozen --extra dev pytest backend/tests -q` |
| Unit tests only | `uv run --frozen --extra dev pytest backend/tests/unit -q` |
| Targeted test | `uv run --frozen --extra dev pytest backend/tests/unit/test_scanner.py::test_name` |
| Coverage | `make test-cov` |
| Lint | `uv run --frozen --extra dev ruff check .` |
| Format | `uv run --frozen --extra dev ruff format .` |
| Typecheck | `uv run --frozen --extra dev mypy backend/src` |
| API smoke test | `curl -s http://localhost:8000/api/health` |

If the repo is moved, stale `.venv` shebangs cause `bad interpreter` errors. Fix with
`uv sync --extra dev`; never edit `.venv` files by hand.

---

## 2. Module Map & Import Rules

```text
backend/src/
├── core/
│   ├── entities/property.py        # PropertyEntity, derived flags/ML helpers
│   ├── entities/investment.py      # InvestmentProfile, PriceHistoryEntry
│   ├── entities/raw_listing.py     # RawListing summary + structured detail fields
│   ├── entities/value_objects.py   # Price, SurfaceArea, Coordinates, enums
│   ├── errors.py                   # DomainError, ScrapingError, PortalBlockedError
│   └── use_cases/
│       ├── scan_listings.py        # ScanFilter, ScanResult, ScanListingsUseCase
│       ├── enrich_listings.py      # EnrichListingsUseCase, EnrichPropertyUseCase
│       └── get_properties.py       # GetPropertiesUseCase
├── ports/                          # typing.Protocol contracts (listing, detail source, repo, raw)
└── adapters/
    ├── api/                        # FastAPI app factory, routers, Pydantic schemas
    ├── scrapers/                   # Bien'ici, ParuVendu, Notaires, normalization
    └── storage/                    # ExcelPropertyRepository, JsonlRawListingRepository
```

**Imports use the absolute package path**: `from backend.src.core...`, `from backend.src.ports...`.
Tests run from the repo root (`pythonpath = ["."]`); `make` additionally sets
`PYTHONPATH=backend/src:backend`.

| Layer | Allowed | Forbidden |
| :--- | :--- | :--- |
| `core/` | stdlib, `core/`, `ports/` | FastAPI, Starlette, Pydantic, httpx, openpyxl, `adapters/` |
| `ports/` | stdlib, `core/` entities | Adapters, infrastructure packages |
| `adapters/` | `core/`, `ports/`, infra libraries | Other adapters (except composition roots) |
| `main.py` / `scripts/main.py` | Everything (wiring only) | Business rules |

`backend/tests/unit/test_architecture_boundary.py` is the executable guard. Never weaken it.

---

## 3. Domain Layer Rules (`core/`)

1. **Entities are immutable**: `@dataclass(frozen=True)`; update with `dataclasses.replace`.
2. **Invariants belong in objects**: validate in `__post_init__` and raise typed errors from
   `core/errors.py`. Do not validate the same rule again in routes or adapters.
3. **No I/O**: no HTTP, file, database, clock-not-injected, or environment access. Pure functions and
   deterministic calculations only.
4. **Behavior with data**: trivial derived properties (`price_per_sqm`, `is_thermal_sieve`,
   `is_private_seller`, floor flags) live on the entity/value object; do not scatter them into
   adapters. Do not add computed valuations, static benchmarks, or scraper-inferred opportunity
   signals — expose raw-source data or directly derived facts only.
5. **Use cases orchestrate**: constructor-injected ports, one public method, return entities or
   frozen result dataclasses. No Pydantic models in `core/`.
6. **Typed errors**: `DomainError` → `InvalidPriceError`, `InvalidSurfaceError`,
   `InvalidCoordinatesError`, `PropertyNotFoundError`, `ScrapingError`. No bare `except:`.
7. **No `Any` in domain logic**: `Any` is limited to `extra_attributes` and raw scraper payloads and
   must be narrowed before entering a domain rule.

**Enrichment rule** (`EnrichListingsUseCase`, `EnrichPropertyUseCase`): detail pages are fetched
out of band or on demand, reuse the 7-day TTL, persist raw detail payloads before updating Excel,
and stop a source on `PortalBlockedError`. Outcomes map to HTTP `200`/`404`/`409`/`503`.

---

## 4. Ports Layer Rules (`ports/`)

- Define contracts with `typing.Protocol` + `@runtime_checkable`; methods are `async` when the
  implementation performs I/O.
- Ports import domain entities for signatures. They never import adapters or concrete libraries.
- Prefer a typed core query DTO over `object`. `ListingSourcePort.fetch_raw_listings` accepts the
  core `ScanFilter` (imported under `TYPE_CHECKING` to avoid a runtime cycle) rather than `object`,
  and its paired `map_raw_listing` returns a domain entity or `None`.
- `ListingDetailSourcePort` exposes `source_name`, `detail_delay_seconds`, `fetch_detail(raw)` and
  `apply_detail(raw, entity)` so enrichment is separate from summary scanning.
- Adding a method to a port requires updating every adapter and its tests in the same change.

---

## 5. Adapters Layer Rules (`adapters/`)

### API adapter (`adapters/api/`)

- **App factory**: `create_app(repository=..., scanner_use_case=..., get_properties_use_case=...,
  enrich_property_use_case=..., raw_repository=...)`; inject via `app.dependency_overrides`. Keep
  `app = create_app()` at module level only for uvicorn.
- **Routers**: `APIRouter(prefix="/api/...", tags=[...])`. Register in `create_app()`.
- **Thin handlers**: validate with `Query(ge=..., le=...)`/Pydantic, delegate to a use case, map to a
  response schema. No scoring, filtering, deduplication, or persistence logic in routes.
- **Schemas**: Pydantic v2 only at the boundary. Use `response_model`, explicit `from_entity`
  mappers, and `Field(default_factory=list)` for mutable defaults. Do not expose domain entities
  directly.
- **Errors**: `HTTPException(404)` for missing resources; 422 is automatic; map domain errors with
  `@app.exception_handler(DomainError)` when adding new domain failures. Keep `{"detail": ...}`.
- **Async**: use `async def` for I/O. Never call blocking network/disk code in the event loop.
- **CORS/config**: permissive CORS is for local dev only. Production origins and secrets come from
  environment settings; never commit them.

### Scraper adapters (`adapters/scrapers/`)

- Implement `ListingSourcePort` with two stages: `fetch_raw_listings` returns complete portal
  payloads as `RawListing` (preserve every field), and `map_raw_listing` normalizes one record into
  a `PropertyEntity` or `None`.
- Implement `ListingDetailSourcePort` for resumable enrichment: `fetch_detail` returns `raw.with_detail(...)`
  with a structured payload (ParuVendu must never store raw HTML), raises `PortalBlockedError` on
  captcha/throttling and `ScrapingError` on other failures; `apply_detail` merges into the profile.
  Keep pacing/batching/TTL in `EnrichListingsUseCase`, not adapters.
- Never discard portal fields in the raw loader; document the observed payload fields and supported
  retrieval filters in `docs/sources/{source}.md` and keep them in sync with fixtures.
- Reuse `normalization.py` helpers (`clean_html_text`, safe parsers, keyword extraction). Do not
  duplicate parsing rules across portals.
- Wrap expected transport/parse failures in `ScrapingError` with portal context; let unexpected bugs
  surface.
- Register the adapter in the composition roots (`api/main.py` if needed, `scripts/main.py`, and
  `scripts/enrich.py`); tests mock HTTP and never hit the network.

### Storage adapter (`adapters/storage/`)

- Implement `PropertyRepositoryPort`. Excel is the current normalized store; keep it replaceable.
- Use `tmp_path` in tests. Never write to `data/properties.xlsx` during tests.
- Preserve deduplication by `external_id` and the column contract in `EXCEL_COLUMNS` (ending with
  `investment_json` for the structured profile); `update_properties` updates matching rows in place.
  Schema changes require a migration note/ADR and updated round-trip tests.
- `JsonlRawListingRepository` implements `RawListingRepositoryPort` for complete raw summary payloads
  plus separate structured detail fields (`data/raw/{source}.jsonl`, append-only, latest-wins on
  read while preserving detail). Use `tmp_path` in tests.

---

## 6. FastAPI Checklist (per endpoint)

- [ ] Router prefix/tags consistent with existing resources.
- [ ] Request model in `schemas.py`; response model explicit and registered via `response_model`.
- [ ] `Annotated[UseCase, Depends(get_x_service)]` used; wiring lives in `create_app()`.
- [ ] Handler validates, delegates, maps — no business logic.
- [ ] Status codes: 200 list/detail/enrich success, 404 missing, 409 enrichment precondition
      (no raw payload / unsupported source), 422 validation, 503 upstream portal failure.
- [ ] Error shape consistent (`{"detail": ...}`); domain errors mapped centrally.
- [ ] `async def` used for I/O; no blocking calls.
- [ ] Test added with `TestClient` + injected fake/temp repository; no network.
- [ ] `docs/api/rest-contract.md` updated.

---

## 7. Testing Rules

- **Unit**: domain invariants, use cases with fake ports, adapters with mocked HTTP/files, API with
  `TestClient(create_app(...))` and `tmp_path`.
- **Integration** (`backend/tests/integration/`, currently empty): one real vertical slice (use case
  → adapter) using fixtures; no network in CI.
- **Naming**: `test_<scenario>_<expected_outcome>`.
- **Coverage**: ≥85% on `core/` and `ports/`. New domain behavior needs a test and a
  `docs/test-matrices/traceability-matrix.md` row.
- Run the targeted test first while iterating, then the full suite before reporting done.

---

## 8. Backend Definition of Done

- [ ] `uv run --frozen --extra dev pytest backend/tests -q` green.
- [ ] `uv run --frozen --extra dev ruff check .` clean.
- [ ] `uv run --frozen --extra dev ruff format --check .` clean.
- [ ] `uv run --frozen --extra dev mypy backend/src` clean.
- [ ] No forbidden imports in `core/`; boundary test green.
- [ ] API contract + TAD docs updated when behavior changed.
- [ ] No secrets, debug prints, or temporary files committed.
