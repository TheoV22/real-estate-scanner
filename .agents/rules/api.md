# FastAPI Standards & API Design Rules

Scope: `backend/src/adapters/api/`. Source of truth for HTTP/FastAPI conventions. The API layer is
an **adapter**: it validates transport input, delegates to a core use case, and maps domain entities
to response schemas. It never contains business rules.

---

## 1. Application Composition

- One app factory: `create_app(repository=None, scanner_use_case=None, get_properties_use_case=None,
  enrich_property_use_case=None, raw_repository=None)` in `adapters/api/main.py`.
- Register routers in the factory; keep `app = create_app()` at module level only for uvicorn.
- Inject use cases with `app.dependency_overrides`:

  ```python
  app.dependency_overrides[get_properties_service] = lambda: get_uc
  app.dependency_overrides[get_scanner_service] = lambda: scanner_use_case
  ```

- Never create a second `FastAPI()` instance, and never construct adapters inside route handlers.
- Use a `lifespan` context manager for shared resources (HTTP clients, DB pools) when they are
  introduced. Close them on shutdown.

---

## 2. Routers & Endpoints

- One `APIRouter` per resource:

  ```python
  router = APIRouter(prefix="/api/properties", tags=["Properties"])
  ```

- Register every router in `create_app()` with `app.include_router(...)`.
- Keep the existing surface stable unless the change is intentional and documented:

  | Method | Path | Purpose |
  | :--- | :--- | :--- |
  | `GET` | `/` | Service discovery / links |
  | `GET` | `/api/health` | Liveness probe |
  | `GET` | `/api/properties` | Slim summary list + filter (city, postal codes, price, surface, pagination) |
  | `GET` | `/api/properties/{property_id}` | Full property detail incl. `investment` block |
  | `POST` | `/api/properties/{property_id}/enrich` | On-demand detail enrichment (200/404/409/503) |
  | `GET` | `/api/properties/export/excel` | Download the Excel workbook |
  | `POST` | `/api/scan` | Trigger a portal scan |

- Path naming: plural nouns, kebab-case for multi-word segments, no verbs in resource paths.
- Static paths (`/export/excel`) must be declared **before** dynamic paths (`/{property_id}`).

---

## 3. Thin Handlers

```python
@router.get("", response_model=list[PropertySummaryResponseSchema])
async def list_properties(
    service: Annotated[GetPropertiesUseCase, Depends(get_properties_service)],
    city: str | None = Query(None, description="Filter by city name"),
    limit: int = Query(100, ge=1, le=500),
) -> list[PropertySummaryResponseSchema]:
    entities = await service.list_properties(city=city, limit=limit)
    return [PropertySummaryResponseSchema.from_entity(entity) for entity in entities]
```

Rules:
1. Validate with `Query(ge=..., le=...)`, `Path(...)`, or a Pydantic request model.
2. Use `Annotated[UseCase, Depends(get_x_service)]` — no global singletons.
3. Delegate immediately; map the result to a response schema.
4. No scoring, filtering, deduplication, persistence, or scraping logic in the handler.
5. Keep handlers ≤ 15 lines; extract a mapper/helper if they grow.

---

## 4. Pydantic v2 Boundary Schemas

- Request/response models live in `adapters/api/schemas.py`.
- Request models: `XxxRequestSchema`; responses: `XxxResponseSchema`.
- Always set `response_model` so OpenAPI and serialization are explicit.
- Provide an explicit mapper (`from_entity`) — do not expose domain entities directly.
- Domain entities never inherit from `BaseModel`; Pydantic stays at the boundary.
- Use `Field(default_factory=list)` / `default_factory=dict` for mutable defaults.
- Validation constraints belong on the schema (`ge=0`, `max_length`, `Literal`, enums), not in the
  route body.
- Reuse pure enums from `core/entities/value_objects.py` (`PropertyType`, `EnergyGrade`, …) — they are
  stdlib `StrEnum`s and safe at the boundary.
- Keep response field names snake_case to match the frontend types. If external camelCase is ever
  required, use a Pydantic alias generator rather than ad-hoc renaming.

---

## 5. Error Handling & Status Codes

| Situation | Status | Shape |
| :--- | :--- | :--- |
| Success (list/detail/action) | `200` | Response DTO |
| Created resource | `201` | Response DTO |
| Invalid query/body | `422` | FastAPI validation body |
| Missing resource | `404` | `{"detail": "Property <id> not found"}` |
| Enrichment precondition (no raw payload / unsupported source) | `409` | `{"detail": "Enrichment <status> for property <id>"}` |
| Upstream portal unavailable/blocked on enrichment | `503` | `{"detail": "Enrichment <status> for property <id>"}` |

- Use `HTTPException(status_code=404, detail=...)` for transport-level failures.
- Map domain errors centrally instead of leaking 500s:

  ```python
  @app.exception_handler(PropertyNotFoundError)
  async def property_not_found_handler(request: Request, exc: PropertyNotFoundError) -> JSONResponse:
      return JSONResponse(status_code=404, detail=str(exc))
  ```

- Never return stack traces, exception reprs, secrets, or raw upstream payloads.
- Expected scraper failures should surface as `ScrapingError` and map to `503`, not crash the app.

---

## 6. Async & Performance

- Use `async def` for routes that perform I/O; the scan endpoint is inherently async.
- Never call blocking libraries (`requests`, `time.sleep`, synchronous file I/O in hot paths) inside
  the event loop; use `httpx.AsyncClient` or an executor.
- Reuse a single `httpx.AsyncClient` per scan/application lifespan instead of creating one per call.
- Bound external calls with timeouts and limits (`limit` query is capped at 500).
- Pagination is explicit: `limit` + `offset`; document defaults.

---

## 7. Configuration, CORS & Security

- Local dev uses permissive CORS; production must allow only configured origins.
- Read configuration (CORS origins, file paths, API base URLs) from environment variables. When the
  config surface grows, introduce `pydantic-settings` via an ADR.
- Never commit secrets or tokens. Never log request bodies containing personal data.
- Validate and bound all user-controlled inputs; never interpolate raw input into file paths or
  commands.
- Keep `/api/health` dependency-free so it can be used as a liveness probe.

---

## 8. API Testing

- Use `fastapi.testclient.TestClient(create_app(...))` with injected fakes/temp repositories.
- Cover: root/health, empty list, scan → list flow, slim list vs full detail contracts, detail 404,
  enrichment 200/404/409/503, filter validation (422), export 404.
- Never hit the network or the real `data/properties.xlsx`.
- When a response schema changes, update:
  1. `adapters/api/schemas.py`
  2. API tests
  3. `frontend/src/types/property.ts`
  4. `docs/api/rest-contract.md`

Example:

```python
@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    repo = ExcelPropertyRepository(file_path=tmp_path / "api.xlsx")
    app = create_app(
        repository=repo,
        get_properties_use_case=GetPropertiesUseCase(repo),
    )
    return TestClient(app)
```

---

## 9. Endpoint Definition of Done

- [ ] Schema + explicit `from_entity` mapper added.
- [ ] `response_model` set; validation constraints on params/schema.
- [ ] Handler delegates to a use case; no business logic.
- [ ] Correct status codes and consistent `{"detail": ...}` errors.
- [ ] Dependency wiring in `create_app()`.
- [ ] API tests added (success + failure + validation).
- [ ] `docs/api/rest-contract.md` updated.
- [ ] `mypy --strict`, `ruff`, and `pytest` pass.
