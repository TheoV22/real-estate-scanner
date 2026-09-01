# Testing Standards & TDD Protocol

## TDD Lifecycle (Red → Green → Refactor)
1. **Red**: Write a failing test that precisely specifies the expected behavior. Run it; confirm it fails *for the right reason*.
2. **Green**: Write the minimum production code needed to pass the test — nothing more.
3. **Refactor**: Clean up — apply SRP, DRY, and clear naming — without changing observable behavior. Re-run tests to confirm green state.
4. **Lint & Format**: Auto-fix with `uv run ruff check --fix .` and format with `uv run ruff format .` before marking the task done.

## Test Layers & Responsibilities

| Layer | Scope | Dependencies & Doubles |
| :--- | :--- | :--- |
| **Unit** | Single function, value object, or use case in isolation | All external dependencies replaced by mock Ports (`typing.Protocol`) |
| **Integration** | One vertical slice (e.g. use case → repository adapter, scraper adapter) | Real test fixtures, mock HTTP server / recorded cassettes |
| **E2E / Contract** | Complete scanning cycle: scraper fetch → parsing → valuation → persistence | Full pipeline execution in staging sandbox |

> [!WARNING]
> Never mix unit and integration concerns in the same file. Keep domain tests lightning fast with zero network/disk I/O.

## Naming & Structure Conventions

- **Test Files**: `backend/tests/unit/test_<module_name>.py`, `backend/tests/integration/test_<adapter_name>.py`
- **Test Functions**: `test_<scenario>_<expected_outcome>`
  - *Example*: `test_scan_properties_filters_out_listings_above_max_price`
  - *Example*: `test_property_entity_raises_on_negative_price`

## Mocking Strategy
- **Unit Tests**: Mock the **Port interface** (`ListingSourcePort`, `PropertyRepositoryPort`), never concrete adapter classes.
- **Integration Tests**: Test real adapter implementations against localized fixtures or mock servers.
- **Forbidden**: Never mock Python built-ins or framework internals directly.

## Coverage Gates
- Minimum test coverage: **85%** on `backend/src/core/` and `backend/src/ports/`.
- Every domain invariant and business calculation must have an explicit test in `docs/test-matrices/traceability-matrix.md`.

## Commands Catalog

| Task | Command |
| :--- | :--- |
| **Run All Tests** | `uv run pytest` |
| **Run Unit Tests Only** | `uv run pytest backend/tests/unit` |
| **Run Integration Tests Only** | `uv run pytest backend/tests/integration` |
| **Run Targeted Test** | `uv run pytest backend/tests/unit/test_scanner.py::test_filter_properties` |
| **Run with Coverage Report** | `uv run pytest --cov=backend/src --cov-report=term-missing` |
