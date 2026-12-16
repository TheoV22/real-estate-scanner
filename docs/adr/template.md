# ADR-XXXX — <Short Decision Title>

> Copy this file to `docs/adr/XXXX-kebab-title.md` using the next sequential number.
> Keep it short, factual, and linked to the code/tests that enforce it.

- **Status**: Proposed | Accepted | Deprecated | Superseded by ADR-YYYY
- **Date**: YYYY-MM-DD
- **Deciders**: <names/roles>
- **Related**: <issue/PR/ADR links>

---

## Context

What problem, constraint, or requirement forces a decision? Include the relevant forces:
architecture boundaries, performance, operability, team constraints, dependencies, and risks.

## Decision

What was chosen? Describe the design precisely enough that another agent can implement it:
- Layer(s) affected and file locations.
- New ports/adapters, dependencies, or configuration.
- Migration/compatibility impact.
- How errors and failure modes are handled.

## Alternatives Considered

| Alternative | Why rejected |
| :--- | :--- |
| <option A> | <reason> |
| <option B> | <reason> |

## Consequences

**Positive**
- <benefit>

**Negative / trade-offs**
- <cost, risk, operational burden>

**Enforcement**
- Architectural guard: `backend/tests/unit/test_architecture_boundary.py`
- Behavioral tests: `<path>::<test_name>`
- Documentation updated: `<paths>`

## Rollout / Migration

Steps to adopt safely (feature flag, backfill, dual-write, deprecation window), and the rollback plan.

## References

- <links to docs, specs, upstream documentation>
