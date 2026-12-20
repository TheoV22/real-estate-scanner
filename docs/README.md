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
| [`adr/0004-raw-capture-and-slim-api.md`](adr/0004-raw-capture-and-slim-api.md) | Why raw portal payloads are stored in JSONL before mapping and the API exposes only a slim frontend contract (partially superseded by ADR-0005) |
| [`adr/0005-detail-enrichment-and-investment-profile.md`](adr/0005-detail-enrichment-and-investment-profile.md) | Why detail enrichment is a separate resumable/polite pass, structured investment profile storage, and the additive nested `investment` API block |
| [`adr/0006-remove-computed-fields-and-on-demand-detail.md`](adr/0006-remove-computed-fields-and-on-demand-detail.md) | Why valuation/benchmark/inferred fields were removed, slim-list vs full-detail API split, on-demand enrichment, and clean Excel schema |
| [`sources/README.md`](sources/README.md) | Per-source endpoints, retrieval filters, raw payload structure, and field inventories |
| [`sources/bienici.md`](sources/bienici.md), [`sources/paruvendu.md`](sources/paruvendu.md), [`sources/notaires.md`](sources/notaires.md) | Source contracts |
| [`adr/template.md`](adr/template.md) | ADR skeleton; copy to `adr/XXXX-kebab-title.md` |

Repository-level agent rules live in the root [`AGENTS.md`](../AGENTS.md),
[`backend/AGENTS.md`](../backend/AGENTS.md), [`frontend/AGENTS.md`](../frontend/AGENTS.md), and
[`.agents/rules/`](../.agents/rules/).

**Sync rule**: a code change that affects architecture, an endpoint, or a domain invariant is not
complete until the relevant document above and its enforcing test are updated.
