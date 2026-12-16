# Living Documentation & TAD (Test-Anchored Documentation)

## 1. The Synchronization Contract

`docs/` is the **Single Source of Truth (SSoT)**. A code change is incomplete until the affected
documentation and test anchors are updated in the same change.

| Change | Required documentation update |
| :--- | :--- |
| Architecture, layers, wiring, dependencies | `docs/architecture/system-overview.md` (+ ADR for structural decisions) |
| New/changed domain invariant or business rule | `docs/test-matrices/traceability-matrix.md` row + test |
| New/changed endpoint, payload, response, status code | `docs/api/rest-contract.md` + API tests |
| New library, database, portal, or protocol | `docs/adr/XXXX-kebab-title.md` |
| User-facing behavior | `README.md` when the quickstart/features change |

If code and docs disagree, the change is not done. Fix the docs or the code before reporting.

---

## 2. Documentation Map

```text
docs/
├── architecture/
│   └── system-overview.md          # Topology, layer contracts, request/scan flows
├── adr/
│   ├── template.md                 # ADR skeleton
│   └── XXXX-kebab-title.md         # Accepted decisions (sequential numbering)
├── api/
│   └── rest-contract.md            # Endpoints, DTOs, error shapes, examples
└── test-matrices/
    └── traceability-matrix.md      # Invariant → enforcing test
```

---

## 3. Mermaid Diagram Rules

1. **Quote labels** containing `()`, `[]`, `:`, `/`, or special characters:
   `node["FastAPI Router (Port 8000)"]`.
2. Use `graph TD` / `graph LR` for topology, layer boundaries, and component relationships.
3. Use `sequenceDiagram` for request lifecycles and the scan pipeline.
4. Use `stateDiagram-v2` for listing/workflow states (e.g. `Discovered → Evaluated → Alerted`).
5. Use `erDiagram` / `classDiagram` for data models and schema relationships.
6. Keep diagrams deterministic: stable node IDs, no external image dependencies, no secrets.

---

## 4. TAD Traceability Matrix

Every domain invariant, business rule, and architectural constraint must be recorded in
`docs/test-matrices/traceability-matrix.md`:

```markdown
| Invariant ID | Requirement / Rule | Domain Component | Enforcing Test |
| :--- | :--- | :--- | :--- |
| `[INV-001]` | Price must be strictly positive | `Price` | `backend/tests/unit/test_value_objects.py` |
| `[INV-004]` | Price per m² is price / surface | `PropertyEntity` | `backend/tests/unit/test_property.py` |
```

Rules:
- IDs are stable; never renumber an existing invariant.
- Every new invariant gets a row and at least one explicit test.
- When a test moves, update the path in the same change.
- The matrix is reviewed during refactors: a row without a passing test is a defect.

---

## 5. ADR Process

1. Copy `docs/adr/template.md` to the next sequential file:
   `docs/adr/0001-hexagonal-architecture.md`.
2. Fill in **Status**, **Context**, **Decision**, **Alternatives Considered**, and **Consequences**.
3. Link the enforcing test suite under Consequences.
4. Update the status to `Accepted` only when implemented; mark superseded ADRs explicitly.

Use an ADR for: new runtime dependencies, new persistence/portal adapters, changes to the layer
contract, replacing FastAPI/Pydantic patterns, or any decision future agents could reasonably
question.

---

## 6. Documentation Quality Bar

- Accurate: commands and paths must be verified against the repo.
- Actionable: imperative rules, no philosophy or vague advice.
- Concise: prefer tables and checklists; avoid duplicating the root `AGENTS.md`.
- Current: no stale references to removed files, packages, or commands.
- Safe: never include secrets, tokens, personal data, or production URLs.
