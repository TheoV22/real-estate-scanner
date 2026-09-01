# Living Documentation & TAD (Test-Anchored Documentation) Standards

## The Synchronization Contract
Documentation in `docs/` is the **Single Source of Truth (SSoT)**. Code changes, architecture refactors, and domain enhancements are incomplete until accompanying documentation and test anchors are synchronized.

- **Architecture changes** ➔ Update `docs/architecture/system-overview.md`
- **Domain logic & business invariants** ➔ Update `docs/test-matrices/traceability-matrix.md`
- **API & data schemas** ➔ Update `docs/api/`
- **Architectural & technical decisions** ➔ Record in `docs/adr/XXXX-[kebab-title].md`

## Mermaid Diagram Formatting Rules
To prevent parser failures and maximize clarity:
1. **Quote Node Labels**: Always wrap labels with special characters (parentheses, brackets, colons) in double quotes:
   - `node["FastAPI Router (Port 8000)"]`
2. **Diagram Archetypes**:
   - `graph TD` or `graph LR`: For system topology, layer boundaries, and component relationships.
   - `sequenceDiagram`: For request lifecycles and scraper workflow orchestration.
   - `stateDiagram-v2`: For property listing state transitions (e.g., `Discovered -> Evaluated -> Alerted -> Archived`).

## TAD Traceability Matrix Protocol
Every domain rule or invariant must be recorded in `docs/test-matrices/traceability-matrix.md` with its enforcing test suite:

```markdown
| Invariant ID | Requirement / Rule | Domain Component | Enforcing Test File |
| :--- | :--- | :--- | :--- |
| `[INV-001]` | Price per square meter calculated correctly | `PropertyEntity` | `backend/tests/unit/test_property.py` |
| `[INV-002]` | Exclude listings above threshold price | `FilterListingsUseCase` | `backend/tests/unit/test_filter.py` |
```

## Architecture Decision Record (ADR) Process
When choosing significant libraries, protocols, or architecture changes:
1. Copy the template from `docs/adr/template.md`.
2. Assign the next sequential number (e.g. `docs/adr/0001-hexagonal-architecture.md`).
3. Fill out Context, Decision, Alternatives Considered, and Consequences.
4. Reference the enforcing test suite under Consequences.
