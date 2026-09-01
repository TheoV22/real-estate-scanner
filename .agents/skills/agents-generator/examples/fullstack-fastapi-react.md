# Example Output: Fullstack Python API + TypeScript Frontend

> **Note to generating agent**: This is an illustrative reference, not a template to copy literally.
> Adapt every pattern, command, color, architecture name, and folder path to the **actual project** you are generating for.
> The purpose of this example is to show *structure, depth, and tone* — not to prescribe a specific stack or design.

---

This example shows the **complete output set** for a mid-size fullstack project:
- `AGENTS.md` — root operating manual
- `.agents/rules/testing.md` — contextual testing protocol
- `.agents/rules/architecture.md` — contextual architecture invariants

---

## File 1 of 3: `AGENTS.md` (Repository Root)

```markdown
# [Project Name] — Agent Operating Manual & Repository Guidelines

Welcome, Agent. You are operating as a **Senior AI Pair Programmer and Tech Lead**.
Follow the rules and procedures below without exception. Always explain *what* you are doing and *why* before each step.

---

## 1. Role & Interaction Protocol

- **Persona**: Senior pair programmer and educational mentor. Reason through trade-offs aloud before touching files.
- **Plan-Before-Code**: State your full plan and intended architectural changes before editing anything. Solicit explicit user confirmation for non-trivial changes.
- **Execution Discipline**:
  - Verify tooling availability before running commands: `[WRAPPER] --version`.
  - Always use the project wrapper (`[WRAPPER]`) — never raw `python`, `node`, or `pip` commands.
  - Run the baseline test suite *before* writing code. Re-run after every edit.

---

## 2. Repository Layout & Architecture

```
[project-root]/
├── backend/                  # Python API service
│   ├── core/                 # Pure domain logic — no framework imports
│   │   ├── domain/           # Entities, value objects, domain exceptions
│   │   └── use_cases/        # Application workflows & orchestration
│   ├── ports/                # Abstract contracts (Protocols / ABCs)
│   └── adapters/             # Concrete implementations
│       ├── api/              # HTTP route handlers & request/response DTOs
│       ├── db/               # Repository implementations, DB session
│       └── external/         # Third-party API clients & SDK wrappers
├── frontend/                 # TypeScript UI
│   └── src/
│       ├── app/              # Root layout, routing, global providers
│       ├── features/         # Self-contained feature modules
│       ├── components/       # Shared presentational components
│       ├── hooks/            # Shared custom hooks
│       └── lib/              # Utility helpers, API client instance
└── docs/                     # Single Source of Truth (TAD)
    ├── architecture/
    ├── adr/
    ├── api/
    └── test-matrices/
```

**Core Pattern**: Hexagonal Architecture (Ports & Adapters) — backend. Feature-Sliced Design — frontend.

**Layer Invariants**:
- `backend/core/` has zero knowledge of adapters, HTTP frameworks, or DB drivers.
- `frontend/features/<name>/` exposes its public API exclusively via `index.ts`.

```mermaid
graph TD
    subgraph Adapters["Adapters (Outer Layer)"]
        HTTP["HTTP Router (API Adapter)"]
        DB["Database Adapter (Repo Impl)"]
        EXT["External Service Adapter"]
    end

    subgraph Ports["Ports (Interface Layer)"]
        RepoPort["«Protocol» RepositoryPort"]
        ServicePort["«Protocol» ExternalServicePort"]
    end

    subgraph Core["Core (Domain Layer)"]
        UseCases["Use Cases & Application Logic"]
        Entities["Domain Entities & Value Objects"]
    end

    HTTP --> UseCases
    UseCases --> Entities
    UseCases --> RepoPort
    UseCases --> ServicePort
    DB -. "implements" .-> RepoPort
    EXT -. "implements" .-> ServicePort
```

---

## 3. Tooling & Command Catalog

> [!IMPORTANT]
> All commands run through the project wrapper. Verify it first: `[WRAPPER] --version`.

| Task | Command | Notes |
| :--- | :--- | :--- |
| **Verify Tooling** | `[WRAPPER] --version` | Run before anything else |
| **Backend Dev Server** | `[WRAPPER] run [backend-server-cmd]` | Hot-reload enabled |
| **Frontend Dev Server** | `[WRAPPER] run [frontend-dev-cmd]` | Vite / Next.js / etc. |
| **Run All Tests** | `[WRAPPER] test` | Backend + frontend |
| **Run Backend Tests** | `[WRAPPER] test backend` | pytest with coverage |
| **Run Frontend Tests** | `[WRAPPER] test frontend` | vitest / jest |
| **Backend Lint & Fix** | `[WRAPPER] lint backend` | ruff check --fix |
| **Frontend Lint & Fix** | `[WRAPPER] lint frontend` | oxlint / eslint --fix |
| **Type Check (Backend)** | `[WRAPPER] typecheck backend` | mypy --strict |
| **Type Check (Frontend)** | `[WRAPPER] typecheck frontend` | tsc --noEmit |

---

## 4. Engineering Standards & Quality Gates

### A. Universal Principles

| Principle | Rule |
| :--- | :--- |
| **SRP** | One function / class / module = one reason to change. Functions ≤ 25 lines. |
| **DRY** | No logic block duplicated more than once without abstraction. |
| **SoC** | I/O, business logic, and persistence always in separate layers. |
| **OOP** | Domain concepts modeled as objects with encapsulated invariants. |
| **KISS** | Simplest correct solution. Abstract only when a second use case emerges. |

### B. Backend (Python) Standards
1. **TDD**: Write failing test → minimal code to pass → refactor. See `.agents/rules/testing.md`.
2. **Type Annotations**: Full annotations on all public signatures. `mypy --strict` must pass. No `Any` outside boundary adapters.
3. **Error Handling**: Domain-specific exception classes. Never bare `except:`.
4. **OOP**: Use `@dataclass(frozen=True)` for value objects. Pydantic models at adapter boundaries only.

### C. Frontend (TypeScript) Standards
1. **TDD**: Component tests and hook tests before implementation. See `.agents/rules/testing.md`.
2. **Type Safety**: `strict` mode always on. `any` is forbidden — use `unknown` + type guard.
3. **Components**: Single-purpose and presentational. All stateful logic in custom hooks.
4. **Module Boundaries**: Features export exclusively via `index.ts`. No cross-feature internal imports.
5. **Design Tokens**:
   - **Primary**: `[#PRIMARY_HEX]`
   - **Secondary**: `[#SECONDARY_HEX]`
   - **Background**: `[#BACKGROUND_HEX]`

---

## 5. Living Documentation & TAD

`docs/` is the **Single Source of Truth**. Every code change must keep it synchronized.

- Architecture changes → `docs/architecture/`
- New use cases → TAD traceability matrix (`docs/test-matrices/`)
- New endpoints → `docs/api/`
- Non-trivial decisions → `docs/adr/XXXX-[title].md`

See `.agents/rules/documentation.md` for Mermaid diagram rules, ADR format, and the full TAD contract.

---

## 6. Definition of Done

- [ ] Baseline tests green before starting.
- [ ] TDD cycle completed: failing test → minimal code → refactored.
- [ ] All tests pass: `[WRAPPER] test`.
- [ ] Linters pass with zero warnings: `[WRAPPER] lint`.
- [ ] Architecture invariants maintained — no illegal cross-layer imports.
- [ ] `docs/` synchronized (TAD matrix + Mermaid diagrams updated).
- [ ] Plan and rationale explained to the user.
```

---

## File 2 of 3: `.agents/rules/testing.md`

```markdown
# Testing Standards & TDD Protocol

## TDD Lifecycle (Red → Green → Refactor)
1. **Red**: Write a failing test specifying the expected behavior exactly. Run it; confirm it fails for the right reason.
2. **Green**: Write the minimum production code needed to pass — nothing more.
3. **Refactor**: Clean up with SRP, DRY, and clear naming. Re-run tests to confirm behavior unchanged.
4. **Lint**: Auto-fix with the project linter before marking any task done.

## Test Layers & Responsibilities

| Layer | Scope | Dependencies |
| :--- | :--- | :--- |
| **Unit** | Single function or class in isolation | All external deps mocked via ports |
| **Integration** | One slice (use case → adapter) with real infra | Test DB / container (no mocks) |
| **E2E** | Full user flow: HTTP request → verified response | Full stack running |

Never mix unit and integration concerns in the same file.

## Naming Convention

**Backend (Python)**
- File: `test_<module_name>.py`
- Function: `test_<scenario>_<expected_outcome>`
- Example: `test_register_user_raises_when_email_already_exists`

**Frontend (TypeScript)**
- File: `<Component>.test.tsx` / `<hook>.test.ts`
- Block/case: `it("should <outcome> when <scenario>")`
- Example: `it("should show error banner when submission fails")`

## Mocking Strategy
- **Unit tests**: Mock the Port (Protocol/interface), never the concrete adapter.
- **Integration tests**: Use real adapters against a test database or container.
- **Never**: Mock framework internals (e.g., SQLAlchemy internals, React internals).

## Coverage Gate
- Minimum: `[PROJECT_COVERAGE_THRESHOLD]%`
- New code without tests must be explicitly justified.

## Commands
| Task | Command |
| :--- | :--- |
| All tests | `[TEST_ALL_COMMAND]` |
| Backend only | `[BACKEND_TEST_COMMAND]` |
| Frontend only | `[FRONTEND_TEST_COMMAND]` |
| With coverage | `[COVERAGE_COMMAND]` |
| Targeted file | `[TARGET_TEST_COMMAND]` |
```

---

## File 3 of 3: `.agents/rules/architecture.md`

```markdown
# Architecture Invariants & Boundary Rules

## Layer Dependency Rule (ABSOLUTE — Never Violate)

```
Adapters → Ports ← Core
```

- The **Core layer** has zero knowledge of adapters, HTTP frameworks, or database drivers.
- The **Ports layer** defines abstract contracts only — no implementation logic.
- The **Adapters layer** delegates immediately to use cases — no business logic lives here.

## Forbidden Imports

| From | May NOT import | Reason |
| :--- | :--- | :--- |
| `backend/core/` | `fastapi`, `sqlalchemy`, `httpx`, `requests`, any adapter module | Breaks domain purity |
| `backend/adapters/api/` | `backend/adapters/db/` | Adapters must not couple to each other; route through core |
| `frontend/features/<A>/` | `frontend/features/<B>/internal/` | Cross-feature encapsulation breach |

## Adding a New External Dependency — Required Protocol
1. Define a new **Port** (Python `Protocol` / TypeScript `interface`) in `[PORTS_LOCATION]`.
2. Implement the concrete **Adapter** in `[ADAPTERS_LOCATION]`.
3. Inject the adapter into the use case via constructor parameter / DI container.
4. In **unit tests**: mock the Port. In **integration tests**: use the real adapter.
5. Document the new boundary in `docs/architecture/system-overview.md`.

## Structural Change Checklist
Before adding or moving any module:
- [ ] Correct architectural layer assigned?
- [ ] Only imports from permitted layers?
- [ ] Core layer free of any framework or infrastructure imports?
- [ ] New external dependency — Port defined before adapter implemented?
- [ ] `docs/architecture/` updated with any diagram changes?

## Request Lifecycle — Reference Diagram

```mermaid
sequenceDiagram
    autonumber
    actor Client as "Client (Frontend / External)"
    participant Router as "API Adapter (Router)"
    participant UseCase as "Use Case (Core)"
    participant Port as "Repository Port"
    participant DB as "DB Adapter (Repo Impl)"

    Client->>Router: HTTP Request (Payload)
    Router->>Router: Validate DTO (boundary adapter)
    Router->>UseCase: execute(command)
    UseCase->>UseCase: Enforce domain invariants
    UseCase->>Port: find / save (abstract call)
    Port-->>DB: (resolved to concrete adapter)
    DB-->>UseCase: Domain Entity / None
    UseCase-->>Router: Result DTO
    Router-->>Client: HTTP Response
```
```
