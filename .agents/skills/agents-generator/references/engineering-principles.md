# Engineering Principles Reference

## Purpose
This is the **single authoritative source** for all code-level engineering standards that every generated `AGENTS.md` and `.agents/rules/` file must encode. Do **not** scatter these principles across other reference files — always point here.

---

## 1. Universal Principles (Language-Agnostic)

### SRP — Single Responsibility Principle
A function, class, or module has **exactly one reason to change**.

- **Measurable gate**: Functions ≤ 25 lines. Classes with ≤ 1 primary domain responsibility.
- **Anti-pattern**: A function that fetches data, transforms it, AND persists it in one body.
- **Correct approach**: Split into `fetch_data()`, `transform()`, `persist()` — each independently testable.

### DRY — Don't Repeat Yourself
Every piece of knowledge or logic has a **single, authoritative representation**.

- **Measurable gate**: No block of logic duplicated more than once without abstraction.
- **Anti-pattern**: Copy-pasting validation logic across multiple route handlers or components.
- **Correct approach**: Extract into a shared validator function, domain service, or utility module.

### SoC — Separation of Concerns
Different concerns (I/O, business logic, presentation, persistence) belong in **different layers or modules**.

- **Measurable gate**: No layer imports from a layer it must not depend on (enforced by architecture invariants and import linting).
- **Anti-pattern**: Business rule validation inside an HTTP route handler or a database model.
- **Correct approach**: Business rules live in the domain/core layer; HTTP and DB are adapters that call into it.

### OOP — Object-Oriented Programming
Model domain concepts as classes/objects with **clear invariants and encapsulated state**.

- Use: Entities, Value Objects, Domain Services, Use Cases as first-class objects.
- **Anti-pattern**: Anemic domain models — bare data structs with all logic scattered in external procedures.
- **Correct approach**: Domain logic belongs inside the domain object or use case, not in the calling layer.

### KISS — Keep It Simple, Stupid
Favor the **simplest solution that correctly solves the problem**. Add abstractions only when a second concrete use case demands them.

- **Anti-pattern**: Introducing abstract factory patterns, plugin registries, or generic base classes for a module with one implementation.
- **Correct approach**: Use the concrete implementation directly. Refactor toward abstraction when a second use case emerges (the "Rule of Three").

---

## 2. Python Specialisation

### Type Annotations
- All function signatures must carry full type annotations (parameters + return type).
- Use `from __future__ import annotations` for forward references.
- **Never** use `Any` outside boundary adapters wrapping truly dynamic external data.
- Prefer `typing.Protocol` for structural subtyping (port interfaces) over ABCs where possible.

### Dataclasses & Value Objects
- Use `@dataclass(frozen=True)` for immutable value objects.
- Use `@dataclass` or Pydantic `BaseModel` for mutable entities and DTOs at boundaries.
- Pydantic models belong **at adapter boundaries** (validation/serialization), **not** inside the core domain layer.

### Error Handling
- Define domain-specific exception classes (e.g. `class EntityNotFoundError(DomainError): ...`).
- Never use bare `except:` or swallow unexpected exceptions silently.
- Raise early, at the boundary closest to the invalid input.

### Measurable Gates

| Rule | Threshold | Enforcer |
| :--- | :--- | :--- |
| Function length | ≤ 25 lines | `ruff` / manual review |
| Cyclomatic complexity | ≤ 10 per function | `ruff C901` |
| Type annotation coverage | 100% on all public signatures | `mypy --strict` |
| Bare `except` clauses | 0 | `ruff E722` |
| `Any` annotations outside boundary adapters | 0 | `mypy` (`disallow_any_explicit`) |
| Unused imports | 0 | `ruff F401` |

---

## 3. TypeScript / JavaScript Specialisation

### Type Safety
- Always enable `strict` mode in `tsconfig.json`.
- Prefer `interface` over `type` alias for object shapes (more extensible, clearer intent for contracts).
- **Never** use `any`. Use `unknown` for truly dynamic data, then narrow with explicit type guards.
- Use generics instead of type casts to preserve type information across module boundaries.

### Component Design (React / Frontend Frameworks)
- Components must be **single-purpose** and presentational by default.
- Stateful logic belongs in **custom hooks** (`useXxx`), not directly in component bodies.
- Props interfaces must be explicit and fully typed — no implicit `{}` or `object`.
- **Measurable gate**: Component JSX/TSX files ≤ 150 lines; custom hook files ≤ 80 lines.

### Module Boundaries
- Each feature module exposes its public API **exclusively** via an `index.ts` barrel file.
- **Never** import from the internal paths of another feature module.
- Shared utilities live in `lib/` or `utils/` — never duplicate utility logic across features.

### Error Handling
- Use typed `Result<T, E>` patterns or discriminated union types for operations that can fail predictably.
- Avoid untyped `try/catch` blocks that swallow error details or cast to `any`.

### Measurable Gates

| Rule | Threshold | Enforcer |
| :--- | :--- | :--- |
| `strict` mode | Always enabled | `tsconfig.json` |
| `any` usage | 0 — use `unknown` + type guard | `@typescript-eslint/no-explicit-any` |
| Component file length | ≤ 150 lines | ESLint `max-lines` |
| Hook file length | ≤ 80 lines | ESLint `max-lines` |
| Cross-feature internal imports | 0 | `eslint-plugin-import` boundaries |

---

## 4. Anti-Pattern Reference Table

| Anti-Pattern | Language | Why It Fails | Correct Approach |
| :--- | :--- | :--- | :--- |
| **God function / God class** | Both | Violates SRP; impossible to unit-test in isolation | Split by concern; one function = one responsibility |
| **Business logic in HTTP handlers** | Python | Mixes I/O (HTTP) with domain logic (SoC violation) | Handler delegates immediately to a use case |
| **Infrastructure import inside core/** | Python | Breaks hexagonal boundary; core becomes framework-dependent | Define a Port (Protocol/ABC); inject the adapter from outside |
| **Copy-pasted validation** | Both | DRY violation; one bug must be fixed in N locations | Extract to a shared, tested validator |
| **`useState` for derived state** | TypeScript | Creates synchronization bugs and unnecessary re-renders | Compute with `useMemo` or derive directly from props/state |
| **Cross-feature internal import** | TypeScript | Tight coupling; encapsulation breach | Use the feature's `index.ts` public API only |
| **`any` type as a workaround** | TypeScript | Erases type safety; hides real bugs | Use `unknown` + type guard, or proper generics |
| **Bare `except: pass`** | Python | Swallows real errors silently | Catch specific exceptions; log or re-raise with context |
| **Mutable default argument** | Python | Shared mutable state across calls (classic footgun) | Use `None` as default; initialize inside the function body |
| **Premature abstraction** | Both | Adds indirection with no concrete second use case | Follow Rule of Three — abstract when the third duplication appears |

---

## 5. Enforcement Mapping

| Principle | Python Enforcer | TypeScript / JS Enforcer |
| :--- | :--- | :--- |
| SRP (function length ≤ 25 lines) | `ruff` / custom AST check | ESLint `max-lines-per-function` |
| DRY (no duplication) | Code review + `pylint` similarity | Code review + ESLint `no-duplicate-imports` |
| Type coverage | `mypy --strict` | `tsc --noEmit` (strict mode) |
| No `any` | `mypy` (`disallow_any_explicit`) | `@typescript-eslint/no-explicit-any` |
| Cyclomatic complexity ≤ 10 | `ruff C901` | ESLint `complexity` rule |
| Unused imports | `ruff F401` | ESLint `no-unused-vars` |
| Architecture invariants | `import-linter` / `pylint` | `eslint-plugin-import` |
