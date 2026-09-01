# Architectural Patterns Reference for AGENTS.md

When drafting the **Architecture & System Design** section of `AGENTS.md`, select and tailor one of the following architectural patterns to match the codebase.

---

## 1. Hexagonal Architecture (Ports & Adapters)
Best suited for Python, Go, Java, or backend services requiring strict separation of business logic from infrastructure.

### Folder Structure
```
backend/
├── core/                  # Pure domain logic & business rules
│   ├── domain/            # Entities, value objects, domain exceptions
│   └── use_cases/         # Application workflows and orchestrations
├── ports/                 # Abstract contracts & interfaces
│   ├── repositories.py    # Database interface contracts (Protocols/ABCs)
│   └── services.py        # External service interfaces (email, payment, LLM)
└── adapters/              # Concrete implementations of ports
    ├── api/               # FastAPI routers, request/response DTOs, middleware
    ├── db/                # SQLAlchemy/SQLModel models, session factories, repo impls
    └── external/          # Third-party API clients (HTTP clients, SDK wrappers)
```

### Agent Invariants
1. **Dependency Direction**: `Adapters` -> `Ports` <- `Core`. `Core` has ZERO dependencies on outer layers.
2. **Purity**: No framework imports (e.g. `fastapi`, `sqlalchemy`, `requests`) inside `core/`.
3. **Mockability**: Tests for use cases must mock ports, never external network calls or database drivers.

---

## 2. Feature-Sliced Architecture (Frontend)
Best suited for React, Vue, Svelte, and modern client applications.

### Folder Structure
```
frontend/src/
├── app/                   # App-wide providers, routing, root layouts
├── features/              # Self-contained feature modules
│   ├── [feature_name]/
│   │   ├── api/           # API fetchers, queries, mutations
│   │   ├── components/    # Feature-specific UI components
│   │   ├── hooks/         # Feature-specific state/lifecycle hooks
│   │   ├── types/         # TypeScript definitions / prop types
│   │   └── index.ts       # Public feature interface
├── components/            # Shared dumb/presentational UI components (buttons, modals)
├── hooks/                 # Shared utilities (useDebounce, useLocalStorage)
└── lib/                   # Utility helpers, styling configs, apiClient instance
```

### Agent Invariants
1. **Encapsulation**: Features must only expose their public API via `index.ts`. Do not import from internal paths of other features.
2. **Component Composition**: Components should remain small and single-purpose; complex state belongs in custom hooks or state stores.
3. **Design Tokens**: UI components must strictly utilize designated Tailwind design classes and theme colors.

---

## 3. Clean Architecture / Onion Architecture
Alternative for enterprise services with domain-driven design (DDD).

```
src/
├── domain/                # Enterprise business rules (Entities)
├── use_cases/             # Application business rules (Interactors)
├── interfaces/            # Interface adapters (Controllers, Presenters, Gateways)
└── infrastructure/        # Frameworks, Web, DB, Devices
```
