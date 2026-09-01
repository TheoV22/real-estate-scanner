# Best Practices for Authoring AGENTS.md and Agent Rules

An `AGENTS.md` file serves as the system contract between human developers and autonomous AI agents. Writing a world-class `AGENTS.md` requires optimizing for agent comprehension, deterministic tool execution, and architectural integrity.

---

## 1. Core Authoring Principles

### A. Actionability Over Philosophy
- **Poor**: "Write clean, robust, and maintainable code." *(Vague, unmeasurable)*
- **World-Class**: "Limit all functions to a single responsibility under 25 lines. Run `uv run ruff check --fix` after any file edit." *(Specific, measurable, enforceable)*

### B. Zero-Guesswork Tooling
LLMs often guess package managers (e.g., trying `npm install` when the project uses `pnpm` or `pip` instead of `uv`).
- Explicitly declare the exact binary, wrapper, and arguments required for:
  - Starting servers
  - Running test suites (both full suite and targeted file runs)
  - Linting, formatting, and type-checking
  - Database migrations and environment verification

### C. Explicit Quality Gates (Pre-Flight & Post-Flight)
AI agents work best when given a strict lifecycle protocol:
1. **Pre-flight**: Run tests / lint on baseline code *before* editing to ensure existing code is green.
2. **Execution**: Apply TDD (failing test -> code -> passing test) or targeted edits.
3. **Post-flight**: Run linters with `--fix`, run tests, and sync documentation.

### D. Architectural Invariants
Agents easily violate architectural boundaries (e.g., importing database drivers into domain logic).
- Explicitly define forbidden imports and dependency directions.
- Example: "The `core/` domain layer must never import from `adapters/`, `fastapi`, or `sqlalchemy`."

---

## 2. Structural Patterns

### Root vs. Subdirectory Rules (Hierarchy)
- **Root `AGENTS.md`**: Repo-wide conventions, overall architecture, persona, universal CLI tools, and definition of done.
- **Subdirectory `AGENTS.md`** (or `.agents/rules/`):
  - `backend/AGENTS.md`: Python/FastAPI specific rules, Pydantic schemas, SQLAlchemy/Alembic migrations, pytest fixtures.
  - `frontend/AGENTS.md`: React patterns, Tailwind color tokens, component hierarchies, state management rules.

---

## 3. Common Anti-Patterns to Avoid

| Anti-Pattern | Why It Fails | Recommended Fix |
| :--- | :--- | :--- |
| **Monolithic Bloat** | Putting 2,000 lines in root `AGENTS.md` wastes token context on every turn. | Keep root `AGENTS.md` concise (< 300 lines) and split deep domain docs into `references/` or subdirectory rules. |
| **Ambiguous Command Paths** | Giving `pytest` without specifying `uv run pytest` causes environment mismatch errors. | Always include the exact command prefix (`uv run`, `pnpm`, `rtk`). |
| **Missing Verification Checks** | Telling the agent to check tools without giving the version command. | Include `rtk --version` or `uv --version` in pre-flight instructions. |
| **Unbounded Modularity** | Letting the agent create arbitrary folders and architecture styles. | Specify the exact architectural blueprint (e.g., Hexagonal with Core/Ports/Adapters). |
