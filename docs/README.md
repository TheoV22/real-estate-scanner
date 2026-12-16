# Documentation Index

`docs/` is the Single Source of Truth (TAD). Start here:

| Document | Purpose |
| :--- | :--- |
| [`architecture/system-overview.md`](architecture/system-overview.md) | Topology, layer contract, domain model, request/scan flows, known gaps |
| [`api/rest-contract.md`](api/rest-contract.md) | Endpoints, request/response DTOs, status codes, examples |
| [`test-matrices/traceability-matrix.md`](test-matrices/traceability-matrix.md) | Invariant/requirement → enforcing test |
| [`adr/0001-lille-location-focus.md`](adr/0001-lille-location-focus.md) | Why the frontend is Lille-only while the backend is location-agnostic |
| [`adr/0002-no-mock-fallbacks-and-strict-postal-scoping.md`](adr/0002-no-mock-fallbacks-and-strict-postal-scoping.md) | Why mock fallbacks were removed and scans are strictly postal-code scoped |
| [`adr/0003-portal-sources-rework.md`](adr/0003-portal-sources-rework.md) | Why PAP/Logic-Immo/SeLoger were dropped and Bien'ici/ParuVendu/Notaires were adopted |
| [`adr/template.md`](adr/template.md) | ADR skeleton; copy to `adr/XXXX-kebab-title.md` |

Repository-level agent rules live in the root [`AGENTS.md`](../AGENTS.md),
[`backend/AGENTS.md`](../backend/AGENTS.md), [`frontend/AGENTS.md`](../frontend/AGENTS.md), and
[`.agents/rules/`](../.agents/rules/).

**Sync rule**: a code change that affects architecture, an endpoint, or a domain invariant is not
complete until the relevant document above and its enforcing test are updated.
