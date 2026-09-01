# `.agents/rules/` — Generation Guide & Skeletons

## What Are `.agents/rules/` Files?

Rule files at `.agents/rules/*.md` are loaded **contextually** by AGY as the agent opens relevant files — unlike the root `AGENTS.md` which is always loaded. This progressive disclosure keeps the root file lean while delivering deep, domain-specific guidance exactly when it is needed.

---

## When to Generate Rule Files

Generate `.agents/rules/` files when **any** of the following is true:

| Condition | Action |
| :--- | :--- |
| Project has **2+ distinct stacks** (e.g. Python backend + TypeScript frontend) | Always generate rule files |
| Root `AGENTS.md` would exceed **~300 lines** if all concerns were included | Split deep sections into rule files |
| A concern requires **specialized guidance** not relevant to all files (e.g. DB migrations, API contracts) | Add a targeted rule file for that concern |
| The team wants **zero-distraction context** — only relevant rules loaded per file type | Generate rule files for each major concern |

**Do not** generate rule files for small, single-stack projects where the root `AGENTS.md` can cover everything concisely.

---

## Naming Conventions

| File | Loaded when agent touches... | Typical Contents |
| :--- | :--- | :--- |
| `.agents/rules/testing.md` | Test files (`test_*.py`, `*.test.ts`, `*.spec.ts`) | TDD cycle, naming conventions, fixture patterns, coverage gates, test commands |
| `.agents/rules/architecture.md` | Core/domain/ports/adapters directories | Layer boundaries, forbidden import rules, invariant checklist, DI patterns |
| `.agents/rules/documentation.md` | `docs/`, ADR files, `README.md` | TAD obligations, Mermaid diagram rules, ADR format, doc-sync rules |
| `.agents/rules/api.md` | Route/controller/handler files | REST conventions, DTO validation, error response shapes, versioning |
| `.agents/rules/frontend.md` | `frontend/`, component/hook files | Component rules, hook patterns, design tokens, state management |
| `.agents/rules/database.md` | Migration files, DB model/schema files | Migration conventions, model naming, transaction patterns, index guidelines |

---

## Skeleton: `.agents/rules/testing.md`

```markdown
# Testing Standards & TDD Protocol

## TDD Lifecycle (Red → Green → Refactor)
1. **Red**: Write a failing test that precisely specifies the expected behavior. Run it; confirm it fails *for the right reason*.
2. **Green**: Write the minimum production code needed to pass the test — nothing more.
3. **Refactor**: Clean up — apply SRP, DRY, and clear naming — without changing observable behavior. Re-run tests.
4. **Lint**: Auto-fix with the project linter before marking the task done.

## Test Layers
- **Unit**: A single function or class in isolation. All external dependencies replaced by test doubles / mocked ports.
- **Integration**: One vertical slice (e.g. use case → repository adapter) against real infrastructure (test DB/container).
- **E2E**: A full user flow from HTTP request to verified response.
- Never mix unit and integration concerns in the same file.

## Naming Convention
- Files: `test_<module>.py` / `<module>.test.ts` / `<module>.spec.ts`
- Functions/cases: `test_<scenario>_<expected_outcome>` / `it("should <outcome> when <scenario>")`

## Coverage Gate
- Minimum coverage threshold: `[PROJECT_COVERAGE_THRESHOLD]%`
- New code without tests must be explicitly justified and approved.

## Commands
| Task | Command |
| :--- | :--- |
| Run all tests | `[TEST_ALL_COMMAND]` |
| Run targeted test | `[TEST_TARGET_COMMAND]` |
| Run with coverage | `[COVERAGE_COMMAND]` |
```

---

## Skeleton: `.agents/rules/architecture.md`

```markdown
# Architecture Invariants & Boundary Rules

## Layer Structure
[Embed the architecture diagram from `AGENTS.md §2` here for in-context reference.]

## Dependency Direction (ABSOLUTE RULE)
```
[OUTER_LAYER] → [INTERFACE_LAYER] ← [CORE_LAYER]
```
The core layer has **zero** knowledge of outer layers. Dependency arrows point **inward only**.

## Forbidden Imports (Never Violate)
- `[CORE_LAYER]` must **never** import from `[ADAPTER_LAYER]` or any infrastructure library (e.g. `fastapi`, `sqlalchemy`, `axios`).
- `[ADAPTER_LAYER]` must **never** contain business logic — delegate immediately to use cases / domain services.
- `[Add any project-specific forbidden import rules here]`

## Adding a New External Dependency — Protocol
1. Define a new Port (Protocol / interface) in `[PORTS_LOCATION]`.
2. Implement the concrete adapter in `[ADAPTERS_LOCATION]`.
3. Inject the adapter into the use case via constructor / dependency injection.
4. In unit tests: mock the **Port**, never the concrete adapter.

## Structural Change Checklist
Before adding or moving any module:
- [ ] Does it belong to the correct architectural layer?
- [ ] Does it only import from layers it is permitted to depend on?
- [ ] Is the domain/core layer free of any framework or infrastructure imports?
- [ ] If adding a new external dependency, has a Port been defined?
```

---

## Skeleton: `.agents/rules/documentation.md`

```markdown
# Living Documentation & TAD (Test-Anchored Documentation) Standards

## The Synchronization Contract
Every code change to a module **must** be accompanied by updates to `docs/`:
- Architecture change → update `docs/architecture/`
- New use case or domain invariant → update TAD traceability matrix
- New API endpoint → update `docs/api/`
- Non-trivial architectural decision → create `docs/adr/XXXX-[title].md`

## Mermaid Diagram Rules
1. **Always quote** node labels containing `()`, `[]`, or `:` — e.g. `node["Label (Detail)"]`.
2. `graph TD` / `graph LR` for layer and component diagrams.
3. `sequenceDiagram` for request/response lifecycles and use-case flows.
4. `stateDiagram-v2` for entity or workflow state machines.
5. `erDiagram` / `classDiagram` for domain models and schemas.

## TAD Traceability Matrix
Maintain `docs/test-matrices/traceability-matrix.md`:

| Requirement / Invariant | Domain Entity / Use Case | Port Interface | Enforcing Test Suite |
| :--- | :--- | :--- | :--- |
| `[REQ-001]` [description] | `[UseCase / Entity]` | `[Port]` | `[test file path]` |

## ADR Format
Every non-trivial architectural decision → `docs/adr/XXXX-[kebab-title].md`:
- **Status**: Proposed | Accepted | Deprecated | Superseded
- **Context**: What problem, constraint, or requirement drove this decision?
- **Decision**: What was chosen and how does it work?
- **Alternatives Considered**: What else was evaluated and why rejected?
- **Consequences**: Positive outcomes, trade-offs, and which test suite validates compliance.
```
