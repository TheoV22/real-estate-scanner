# TAD Traceability Matrix (Test-Anchored Documentation)

This matrix maps core system requirements, business logic invariants, and architectural constraints to the automated test suites enforcing them.

| ID | Requirement / Domain Invariant | Core Entity / Use Case | Port Contract | Enforcing Test Suite |
| :--- | :--- | :--- | :--- | :--- |
| `[INV-001]` | Property price per square meter calculation | `PropertyEntity` | N/A | `backend/tests/unit/test_property.py` |
| `[INV-002]` | Price must be positive non-zero value | `Price` Value Object | N/A | `backend/tests/unit/test_value_objects.py` |
| `[INV-003]` | Deduplication of existing listing IDs | `ScanListingsUseCase` | `PropertyRepositoryPort` | `backend/tests/unit/test_scanner.py` |
| `[INV-004]` | High-yield alert trigger logic | `EvaluateDealUseCase` | `NotificationPort` | `backend/tests/unit/test_evaluation.py` |
| `[INV-005]` | Core layer imports zero infrastructure packages | Hexagonal Architecture Boundary | N/A | `backend/tests/unit/test_architecture_boundary.py` |
| `[INV-006]` | Function length $\le$ 25 lines & strict typing | Code Quality Standards | N/A | `uv run ruff check .` / `uv run mypy backend/src` |
| `[INV-007]` | Persistent Excel serialization and querying | `ExcelPropertyRepository` | `PropertyRepositoryPort` | `backend/tests/unit/test_excel_repository.py` |
| `[INV-008]` | Bien'ici search payload normalization & DTO mapping | `BienIciAdapter` | `ListingSourcePort` | `backend/tests/unit/test_bienici_adapter.py` |
| `[INV-009]` | REST API routing, filters and scan triggers | FastAPI Router | N/A | `backend/tests/unit/test_api.py` |
