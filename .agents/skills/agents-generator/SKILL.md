---
name: agents-generator
description: >-
  Generates or updates a world-class, project-specific AGENTS.md and .agents/rules/ contextual
  rule files for the codebase. Use this skill whenever the user asks to create, initialize,
  update, audit, or generate AGENTS.md, agent rules, repository guidelines, AI coding standards,
  living documentation (TAD), or operational instructions.
---

# AGENTS.md Generator Skill

This skill guides the agent in analyzing any codebase and generating a comprehensive, high-rigor `AGENTS.md` file — and, where warranted, scoped `.agents/rules/` contextual rule files — tailored to the project's stack, architecture, tooling, and team conventions. It embeds **TAD (Test-Anchored Documentation)**, clean Mermaid diagrams, and strict quality gates.

---

## Operating Workflow

```mermaid
graph TD
    A["Phase 1: Codebase Reconnaissance"] --> B["Phase 2: Discovery & Output Mapping"]
    B --> C["Phase 3: Synthesis from Templates"]
    C --> D["Phase 4: Command Verification"]
    D --> E["Phase 5: Output Decision Tree & File Generation"]
```

---

### Phase 1: Codebase Reconnaissance

1. **Run the Repository Inspector** to extract languages, dependencies, scripts, linters, and layout:
   ```bash
   python3 .agents/skills/agents-generator/scripts/inspect_repo.py .
   ```
2. **Inspect core configuration files**:
   - Package managers & manifests: `pyproject.toml`, `package.json`, `Cargo.toml`, `go.mod`
   - Build / task runners: `Makefile`, `Taskfile.yml`, `justfile`, `docker-compose.yml`
   - Linters & formatters: `ruff.toml`, `.oxlintrc.json`, `.eslintrc`, `biome.json`, `.prettierrc`
   - Test configs: `pytest.ini`, `vitest.config.ts`, `jest.config.js`
   - Documentation dirs: `docs/`, `backend/docs/`, `frontend/docs/`
   - Existing agent config: `AGENTS.md` (root + subdirectories), `.agents/rules/`

---

### Phase 2: Discovery & Output Mapping

**Before writing a single line of output**, complete this mapping table. Every discovery question must resolve to a concrete answer that drives a specific output section.

| Discovery Question | Where to Look | Maps to Output |
| :--- | :--- | :--- |
| What CLI wrapper is required? (`uv`, `pnpm`, `make`, `rtk`, …) | `Makefile`, `package.json` scripts, `pyproject.toml` | §3 Tooling & Command Catalog |
| What is the agent's operating persona / tone? | Ask the user if not specified | §1 Role & Interaction Protocol |
| What architectural pattern fits the codebase? | Inspector output + [architecture-patterns.md](./references/architecture-patterns.md) | §2 Repository Layout & Architecture |
| Does the project include a frontend stack? | Inspector `languages` / `frameworks` output | §4C (include only if yes) |
| Is a design system / color palette defined? | `tailwind.config.*`, design token files, user input | §4C Design Tokens (include only if yes) |
| Which engineering principles must be enforced? | [engineering-principles.md](./references/engineering-principles.md) | §4 Engineering Standards |
| What docs/ structure is needed? | [documentation-standards.md](./references/documentation-standards.md) | §5 Living Documentation |
| Is the project multi-stack or large enough for rule files? | Stack count from inspector + expected AGENTS.md length | Phase 5 decision tree |
| Are specialized runbooks / skills / tool integrations needed? | Complex scripts/workflows in `scripts/`, CI/CD, DB tasks | Delegate to native skill `agy-customizations` |

---

### Phase 3: Synthesis from Templates

1. **Base template**: [references/AGENTS.md.tmpl](./references/AGENTS.md.tmpl)
   - Honor every `<!-- CONDITIONAL [X] -->` marker — include the section only when condition X is met.
   - **Do not** copy engineering principle prose from the template. The template's §4 is a thin summary shell. Populate it using `engineering-principles.md` exclusively.
2. **Authoring quality**: [references/authoring-guide.md](./references/authoring-guide.md) + [references/documentation-standards.md](./references/documentation-standards.md)
   - Zero ambiguity, zero philosophy. Every rule must be actionable and measurable.
   - Command tables must include exact wrappers and flags.
3. **Engineering standards**: [references/engineering-principles.md](./references/engineering-principles.md)
   - This is the single source of truth for OOP, DRY, SoC, SRP, KISS, and their enforcement tooling.
4. **CLI patterns**: [references/tooling-and-workflows.md](./references/tooling-and-workflows.md)
5. **Rule file skeletons** (when applicable): [references/rules-templates.md](./references/rules-templates.md)
6. **Reference example**: [examples/fullstack-fastapi-react.md](./examples/fullstack-fastapi-react.md)

---

### Phase 4: Command Verification

Before finalizing any output file:
- Confirm every command in the command catalog exists and works, or add a clear fallback note.
- Confirm environment verification commands are present (e.g. `uv --version`, `node -v`, `rtk --version`).
- Confirm test and lint commands match the discovered config files exactly.

---

### Phase 5: Output Decision Tree & File Generation

Follow this tree to determine **every file to generate**. Do not stop at `AGENTS.md` alone.

```
ALWAYS:
└── AGENTS.md  (repository root)
    ├── Use AGENTS.md.tmpl as base.
    ├── Apply CONDITIONAL markers — include sections only when conditions are met.
    └── Keep it ≤ 300 lines. If it would exceed that, move deep content to rule files below.

IF project has 2+ distinct stacks (e.g. Python backend + TypeScript frontend):
├── backend/AGENTS.md   — backend commands, Python standards, DB/migration patterns
└── frontend/AGENTS.md  — frontend commands, TS/component standards, design tokens

IF multi-stack OR root AGENTS.md would exceed ~300 lines:
└── .agents/rules/  (use skeletons from references/rules-templates.md)
    ├── testing.md        — TDD protocol, naming, coverage gates, test commands
    ├── architecture.md   — Layer boundaries, forbidden imports, DI pattern, invariant checklist
    ├── documentation.md  — TAD obligations, Mermaid rules, ADR format, doc-sync contract
    └── [optional]
        ├── api.md        — REST conventions, DTO validation, error shapes, versioning
        ├── frontend.md   — Component rules, hook patterns, design tokens
        └── database.md   — Migration conventions, model naming, transaction patterns

IF project needs dedicated procedural skills, runbooks, hooks, or MCP configs:
└── Delegate to native skill `agy-customizations`
    └── Creates .agents/skills/<name>/SKILL.md, hooks.json, or mcp_config.json following native Antigravity specifications.

IF docs/ is absent or needs scaffolding:
└── docs/
    ├── architecture/system-overview.md    (stub with architecture diagram)
    ├── adr/template.md                    (ADR template from documentation-standards.md §4)
    └── test-matrices/traceability-matrix.md  (TAD matrix stub)
```

**After generation**:
1. Present every generated file to the user with a concise summary of: rules established, architectural patterns enforced, engineering gates, and TAD standards embedded.
2. Confirm the command catalog has been verified and every listed command is runnable in the project's environment.
