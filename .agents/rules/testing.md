# Testing Standards & TDD Protocol

## 1. TDD Lifecycle (Red → Green → Refactor)

1. **Red**: write a failing test that specifies the behavior exactly. Run it; confirm it fails for
   the right reason (not an import/typo error).
2. **Green**: write the minimum production code needed to pass — nothing more.
3. **Refactor**: apply SRP, DRY, and clear naming without changing observable behavior. Re-run tests.
4. **Gates**: run lint, format, typecheck, and the full suite before reporting done.

---

## 2. Test Layers

| Layer | Scope | Dependencies / doubles |
| :--- | :--- | :--- |
| **Unit** | Value object, entity, use case, or adapter in isolation | Fake ports; mocked HTTP/files; `tmp_path` |
| **API** | Route → use case → schema mapping | `TestClient(create_app(...))` with injected fakes/temp repo |
| **Integration** | One vertical slice (use case → real adapter) | Fixtures / recorded responses; no live network |

Never mix unit and integration concerns in one file. Domain tests must be fast and free of network,
disk, and clock dependencies.

Current baseline: **93 unit tests** in `backend/tests/unit/`; `backend/tests/integration/` is empty
and reserved for real vertical slices.

---

## 3. Naming & Structure

- Files: `backend/tests/unit/test_<module>.py`.
- Functions: `test_<scenario>_<expected_outcome>`.
  - `test_property_entity_raises_on_negative_price`
  - `test_scan_properties_deduplicates_existing_external_ids`
  - `test_evaluate_deal_returns_excellent_for_large_discount`
- One behavior per test; arrange/act/assert with clear sections when non-trivial.
- Use `pytest.fixture` for wiring; use `tmp_path` for Excel files (never the real
  `data/properties.xlsx`).

---

## 4. Mocking Strategy

- **Unit tests**: fake the **Port** (`ListingSourcePort`, `ListingDetailSourcePort`,
  `PropertyRepositoryPort`, `RawListingRepositoryPort`, `NotificationPort`) or mock `httpx`
  responses. Never mock framework internals. Use `tmp_path` for JSONL raw-store tests and `asyncio`
  sleep injection for enrichment pacing tests.
- **API tests**: inject a use case or a temp repository through `create_app(...)`; override
  dependencies when needed.
- **Forbidden**: live network calls, writing to the real Excel file, sleeping, or relying on test
  execution order.

Example fake port:

```python
class FakeRepository:
    def __init__(self) -> None:
        self.saved: list[PropertyEntity] = []

    async def get_existing_ids(self) -> set[str]:
        return {p.external_id for p in self.saved}

    async def save_properties(self, properties: list[PropertyEntity]) -> int:
        self.saved.extend(properties)
        return len(properties)
```

---

## 5. Coverage Gate

- **≥ 85%** on `backend/src/core/` and `backend/src/ports/` (current: core ≈ 94%, ports 100%).
- Total baseline: 88%.
- Every domain invariant/business rule must have an explicit test and a row in
  `docs/test-matrices/traceability-matrix.md`.
- New code without tests must be explicitly justified and approved.

Run the focused coverage gate:

```bash
uv run --frozen --extra dev pytest \
  --cov=backend/src/core --cov=backend/src/ports --cov-fail-under=85 \
  backend/tests -q
```

---

## 6. Commands

| Task | Command |
| :--- | :--- |
| Setup / repair env | `uv sync --extra dev` |
| All tests | `uv run --frozen --extra dev pytest backend/tests -q` |
| Unit tests only | `uv run --frozen --extra dev pytest backend/tests/unit -q` |
| Integration tests only | `uv run --frozen --extra dev pytest backend/tests/integration -q` |
| Targeted test | `uv run --frozen --extra dev pytest backend/tests/unit/test_scanner.py::test_name` |
| With coverage | `make test-cov` or `uv run --frozen --extra dev pytest --cov=backend/src --cov-report=term-missing backend/tests` |
| Frontend gate | `cd frontend && npm run build` (no test runner configured) |

> `--extra dev` is mandatory: without it `uv` will not install pytest/ruff/mypy in the project env.
