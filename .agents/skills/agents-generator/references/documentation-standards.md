# Living Documentation & TAD (Test-Anchored Documentation) Reference

In modern AI-Assisted Software Engineering (AI-SWE), documentation is an active, executable single source of truth (SSoT). It bridges architecture, domain logic, and automated tests to ensure zero drift between written specs and actual system behavior.

---

## 1. The Core TAD Philosophy

TAD enforces a bi-directional contract:
1. **Architecture & Domain Invariants** are defined in `docs/` using structured markdown and clean Mermaid diagrams.
2. **Every invariant, use-case, and boundary contract** documented in `docs/` is anchored directly to automated test suites (`pytest`, `vitest`).
3. **No Code without Doc & Test Sync**: An AI agent cannot modify business rules or architecture without updating both the test suite and the corresponding documentation in `docs/`.

```mermaid
graph LR
    subgraph SSoT["Single Source of Truth (docs/)"]
        A["1. Architecture & ADRs"]
        B["2. Domain Invariants & Contracts"]
    end

    subgraph Verification["Automated Test Suites"]
        C["3. Unit & Integration Tests (TDD)"]
        D["4. Boundary & Invariant Tests"]
    end

    subgraph Implementation["Source Code"]
        E["5. Core Domain & Use Cases"]
        F["6. Adapters & UI Components"]
    end

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F -. "Continuous Sync" .-> SSoT
```

---

## 2. Standard `docs/` Directory Structure

When generating documentation for a project or module (`backend/docs/`, `frontend/docs/`, or repo-level `docs/`), adhere to this structure:

```text
docs/
├── architecture/
│   ├── system-overview.md       # C4/Hexagonal architecture, layer boundaries, dependency rules
│   ├── domain-models.md         # Domain entities, value objects, invariants, ER/Class models
│   └── data-flows.md            # Sequence diagrams for core use-cases & lifecycles
├── adr/                         # Architecture Decision Records
│   ├── template.md              # Template for recording architectural decisions
│   └── 0001-hexagonal-architecture.md
├── api/                         # OpenAPI specs, REST contracts, request/response DTOs
└── test-matrices/               # TAD traceability matrix (Feature -> Contract -> Test File)
```

---

## 3. Mermaid Diagram Standards for AI Software Engineering

Mermaid diagrams provide visual clarity for both human reviewers and AI agents. Follow these strict formatting rules:

### Rule 1: Always Quote Node Labels with Special Characters
Unquoted parentheses, brackets, or colons cause parser crashes.
- **Incorrect**: `A[FastAPI (Port 8000)] --> B[Core Domain]`
- **Correct**: `A["FastAPI (Port 8000)"] --> B["Core Domain"]`

### Rule 2: Use Appropriate Diagram Archetypes

#### A. Hexagonal / Layer Architecture (`graph TD` or `graph LR`)
```mermaid
graph TD
    subgraph Adapters["Adapters (Infrastructure)"]
        HTTP["FastAPI Router / REST API"]
        DB["PostgreSQL / SQLAlchemy Adapter"]
        EXT["External Services / Notification Adapter"]
    end

    subgraph Ports["Ports (Interfaces & Contracts)"]
        RepoPort["«Protocol»<br/>UserRepositoryPort"]
        NotifyPort["«Protocol»<br/>NotificationPort"]
    end

    subgraph Core["Core (Pure Business Logic)"]
        UserDomain["User Domain Entity"]
        RegisterUseCase["RegisterUserUseCase"]
    end

    HTTP --> RegisterUseCase
    RegisterUseCase --> UserDomain
    RegisterUseCase --> RepoPort
    RegisterUseCase --> NotifyPort
    DB -. "implements" .-> RepoPort
    EXT -. "implements" .-> NotifyPort
```

#### B. Request Lifecycle / Use-Case Flow (`sequenceDiagram`)
```mermaid
sequenceDiagram
    autonumber
    actor Client as "User / Frontend"
    participant Router as "API Adapter (FastAPI)"
    participant UseCase as "RegisterUserUseCase (Core)"
    participant Repo as "UserRepoAdapter (DB)"

    Client->>Router: POST /api/v1/users (Payload)
    Router->>Router: Validate Schema (Pydantic DTO)
    Router->>UseCase: execute(command)
    UseCase->>UseCase: Validate Domain Invariants
    UseCase->>Repo: find_by_email(email)
    Repo-->>UseCase: None (User does not exist)
    UseCase->>Repo: save(new_user)
    Repo-->>UseCase: Saved User Entity
    UseCase-->>Router: UserResultDTO
    Router-->>Client: 201 Created (JSON Response)
```

#### C. Domain State Machine (`stateDiagram-v2`)
```mermaid
stateDiagram-v2
    [*] --> Draft: User creates health plan
    Draft --> PendingReview: Submit for clinical review
    PendingReview --> Approved: Clinician approves
    PendingReview --> Rejected: Incomplete data
    Rejected --> Draft: User updates entries
    Approved --> Active: Plan start date reached
    Active --> Completed: Duration elapsed
    Active --> Cancelled: User cancels
    Completed --> [*]
    Cancelled --> [*]
```

---

## 4. Architecture Decision Record (ADR) Template

Every non-trivial architectural choice should be recorded in `docs/adr/XXXX-[title].md`:

```markdown
# ADR-0001: [Title of Architectural Decision]

- **Status**: [Proposed | Accepted | Deprecated | Superseded]
- **Date**: YYYY-MM-DD
- **Author**: [AI Pair Programmer / Tech Lead]

## Context & Problem Statement
[Describe the problem, requirements, constraints, and technological context.]

## Decision
[Explain the chosen solution, architectural pattern, library, or protocol.]

## Rationale & Alternatives Considered
- **Alternative A**: [Pros / Cons]
- **Alternative B**: [Pros / Cons]
- **Chosen Option Rationale**: [Why this option satisfies our KISS, performance, and scalability goals.]

## Consequences & TAD Invariants
- **Positive**: [What becomes easier]
- **Negative / Trade-offs**: [What constraints are introduced]
- **Test Anchoring**: [Which test suite validates compliance with this ADR]
```

---

## 5. TAD Traceability Matrix Template

Place in `docs/test-matrices/traceability-matrix.md`:

| Requirement / Invariant | Core Domain Entity / Use Case | Interface Port | Enforcing Test Suite |
| :--- | :--- | :--- | :--- |
| **REQ-001**: Unique user email | `RegisterUserUseCase` | `UserRepositoryPort` | `tests/unit/test_register_user.py` |
| **REQ-002**: Function length $\le$ 25 lines | All modules | N/A | `uv run ruff check` / AST Lint |
| **REQ-003**: Theme color tokens | Frontend UI | Design Tokens | `tests/frontend/theme.test.tsx` |
