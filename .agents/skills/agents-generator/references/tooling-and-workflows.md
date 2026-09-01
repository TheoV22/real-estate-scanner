# Tooling & CLI Workflows Reference for AGENTS.md

A high-quality `AGENTS.md` provides an unambiguous command matrix so the agent never has to guess syntax, tool wrappers, or flag combinations.

> **Scope of this file**: CLI wrappers and command patterns only.
> For TDD lifecycle steps, see `references/engineering-principles.md §2 (Python)` or `§3 (TypeScript)`.
> For documentation sync obligations, see `references/documentation-standards.md`.

---

## 1. Tool Wrappers & Execution Discipline

When a project specifies a dedicated command runner, **all commands must go through that runner**. Always include the runner explicitly — never assume the agent will infer it.

### `rtk` (Run Tool Kit / Repo Tool Kit)
- **Pre-check**: `rtk --version` — if missing, stop and prompt the user to install it.
- **Execution pattern**: `rtk run <target>` or `rtk test`

### Python Ecosystem (`uv` / `poetry` / `venv`)
- **uv (Recommended Modern Standard)**:
  - Run scripts: `uv run python <script.py>`
  - Run tests: `uv run pytest`
  - Run targeted test: `uv run pytest <path/to/test_file.py>::<test_function>`
  - Add dependency: `uv add <package>`
  - Lint & Auto-Fix: `uv run ruff check --fix .`
  - Format: `uv run ruff format .`
  - Type check: `uv run mypy .`

### JavaScript / TypeScript Ecosystem (`npm` / `pnpm` / `bun`)
- **Development**: `pnpm dev` / `npm run dev`
- **Build**: `pnpm build` / `npm run build`
- **Test**: `pnpm vitest run` / `npx vitest run` / `npm test`
- **Lint & Auto-Fix**: `pnpm oxlint` / `npx oxlint` / `npm run lint`
- **Format**: `pnpm prettier --write .` / `npx prettier --write .`
- **Type check**: `pnpm tsc --noEmit` / `npx tsc --noEmit`

### `make` / `Taskfile`
- **Verify**: `make --version` / `task --version`
- **Pattern**: Prefer `make <target>` over repeating verbose command chains — keeps AGENTS.md command tables short and consistent.

---

## 2. Command Table Authoring Rules

When writing the command catalog in `AGENTS.md §3`:

1. **Always include the wrapper prefix** — `uv run pytest`, not just `pytest`.
2. **Include a verification row** — the agent must check tool availability before running anything.
3. **Separate "run all" from "run targeted"** — agents need the targeted form to iterate quickly.
4. **Include exact flags** — `ruff check --fix` not just `ruff check`.
5. **Mark optional commands** as conditional (e.g., frontend commands in a backend-only project).
