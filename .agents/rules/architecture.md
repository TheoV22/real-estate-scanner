# Architecture Invariants & Boundary Rules

## Layer Structure & Dependency Rules

The backend strictly follows **Hexagonal Architecture (Ports & Adapters)**.

```
Adapters (Outer) ──► Ports (Interfaces) ◄── Core (Domain)
```

1. **Core Layer (`backend/src/core/`)**: Pure domain logic and use-case orchestrators.
2. **Ports Layer (`backend/src/ports/`)**: Structural typing contracts (`typing.Protocol`).
3. **Adapters Layer (`backend/src/adapters/`)**: Concrete drivers for HTTP, databases, third-party scrapers, and notifications.

### Invariant Hierarchy
- **Dependencies Point Inward Only**: Outer layers depend on inner layers; inner layers have ZERO knowledge of outer layers.
- **Pure Domain**: The `core/` directory contains standard library Python and immutable dataclasses only.

```mermaid
graph TD
    subgraph Adapters["Adapters (Outer Layer)"]
        A1["Scraper Adapters"]
        A2["API Router / FastApi"]
        A3["Database (SQLAlchemy / SQLite)"]
        A4["Notifier (Webhook / SMTP)"]
    end

    subgraph Ports["Ports (Interface Layer)"]
        P1["«Protocol» ListingSourcePort"]
        P2["«Protocol» PropertyRepositoryPort"]
        P3["«Protocol» NotificationPort"]
    end

    subgraph Core["Core (Domain Layer)"]
        C1["ScanPropertiesUseCase"]
        C2["EvaluateDealUseCase"]
        C3["Property, Price, Listing Value Objects"]
    end

    A1 -. "implements" .-> P1
    A3 -. "implements" .-> P2
    A4 -. "implements" .-> P3

    A2 --> C1
    A2 --> C2
    C1 --> C3
    C1 --> P1
    C1 --> P2
    C1 --> P3
    C2 --> C3
```

## Forbidden Imports

| Source Directory | Forbidden Imports | Justification |
| :--- | :--- | :--- |
| `backend/src/core/` | `fastapi`, `httpx`, `requests`, `sqlalchemy`, `playwright`, `bs4`, `backend/src/adapters/` | Domain purity; core must remain fully decoupled from delivery/infrastructure |
| `backend/src/ports/` | `backend/src/adapters/`, concrete driver packages | Interfaces must not know concrete implementations |
| `backend/src/adapters/<pkg_a>` | `backend/src/adapters/<pkg_b>` | Adapters must not directly couple to each other; coordinate via use cases in core |

## Adding a New External Service / Portal Source
1. **Define Port**: Declare a new protocol in `backend/src/ports/` (e.g. `ListingSourcePort`).
2. **Implement Adapter**: Implement the port in `backend/src/adapters/` (e.g. `backend/src/adapters/scrapers/immoweb.py`).
3. **Inject Dependency**: Pass the adapter into the use-case constructor via dependency injection.
4. **Unit Test**: Test use cases by passing mock port implementations.
5. **Update Documentation**: Record the boundary and data contracts in `docs/architecture/`.

## Structural Change Checklist
Before submitting or merging architectural modifications:
- [ ] Is the new code placed in the correct architectural layer?
- [ ] Does `core/` remain 100% free of framework / network / database imports?
- [ ] Is every external integration accessed via a Port protocol?
- [ ] Are all domain models using `@dataclass(frozen=True)` or encapsulated classes?
- [ ] Have architecture diagrams in `docs/architecture/system-overview.md` been updated?
