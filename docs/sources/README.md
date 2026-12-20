# Portal Source Contracts

This directory documents each live listing source the scanner talks to. It is the reference for
**what the raw loader captures**, **what detail enrichment adds**, and **which filters the portal
actually supports**.

The code is the executable contract; these documents explain it. When a portal changes, update the
matching adapter, its fixtures/tests, and the source document in the same change.

| Source | Adapter | Document | Status |
| :--- | :--- | :--- | :--- |
| Bien'ici | `BienIciAdapter` | [`bienici.md`](bienici.md) | Verified (JSON API + detail JSON) |
| ParuVendu | `ParuVenduAdapter` | [`paruvendu.md`](paruvendu.md) | Verified (server-rendered HTML + structured detail extraction) |
| Notaires | `NotairesAdapter` | [`notaires.md`](notaires.md) | Verified (public JSON API + annonce detail JSON) |

Dropped sources (PAP, Logic-Immo, SeLoger) are documented in
[`../adr/0003-portal-sources-rework.md`](../adr/0003-portal-sources-rework.md).

---

## 1. Two-stage adapter contract + detail enrichment

Every source adapter implements two ports:

```python
# ListingSourcePort — discovery and normalization
async def fetch_raw_listings(scan_filter: ScanFilter) -> list[RawListing]: ...
def map_raw_listing(raw: RawListing) -> PropertyEntity | None: ...


# ListingDetailSourcePort — resumable detail-page enrichment
async def fetch_detail(raw: RawListing) -> RawListing: ...
def apply_detail(raw: RawListing, entity: PropertyEntity) -> PropertyEntity: ...
```

1. **Raw loader** — retrieves the portal response and stores the complete record in
   `RawListing.payload`. Nothing is discarded at this stage.
2. **Mapper** — projects the raw summary record into the domain `PropertyEntity`, including a
   summary `InvestmentProfile`. Rows that cannot satisfy the domain contract (missing
   price/surface, viager, unsupported type) return `None`.
3. **Detail enrichment** — `EnrichListingsUseCase` (run via `make enrich` / `scripts/enrich.py`)
   reads stale in-scope properties from the Excel store, finds their stored raw summary, calls
   `fetch_detail`, persists the **structured** detail payload with the raw listing, then applies
   `apply_detail` and updates the normalized row. Detail pages are never fetched inline during
   `/api/scan`.

The scan use case persists raw listings **before** mapping, so unmappable rows are still available
for later enrichment. Raw summaries and structured detail data are written to
`data/raw/{source}.jsonl` (git-ignored). Detail payloads live in separate `detail_payload`,
`detail_fetched_at`, and `detail_schema_version` fields so a later summary refresh preserves them.

| Source | Detail request | Structured detail payload | Detail delay |
| :--- | :--- | :--- | :--- |
| Bien'ici | `GET /realEstateAd.json?id=<id>` | Complete detail ad JSON | 0.5 s |
| ParuVendu | `GET <stored detail URL>` | Compact JSON extraction (no raw HTML) | 3.0 s |
| Notaires | `GET .../annonces/v1/annonces/<id>` | Complete annonce detail JSON | 10.0 s |

Politeness and resumability live in the use case: default TTL is 7 days, default batch limit is 20
detail requests per source per run (`--batch-limit`), failed attempts count toward the cap, and a
`PortalBlockedError` (captcha/throttling) stops that source while keeping all enrichment already
persisted in the run.

## 2. Scan criteria

`ScanFilter` is the caller-provided scope:

| Field | Type | Meaning |
| :--- | :--- | :--- |
| `city` | `str \| None` | City name when no postal code is provided |
| `postal_codes` | `tuple[str, ...]` | One or more 5-digit French postal codes; expanded into one fetch per code |
| `min_price` / `max_price` | `float \| None` | Sale price bounds (EUR) |
| `min_surface` | `float \| None` | Minimum living surface (m²) |
| `property_type` | `str \| None` | `apartment`, `house`, `building`, ... |
| `limit` | `int` | Maximum listings requested per source call |

The use case applies `ScanFilter.matches_listing` as the authoritative filter after mapping, so no
out-of-scope listing is evaluated or persisted even if a portal ignores a filter.

## 3. Field inventory legend

Each source document lists the fields observed in the portal response:

| Column | Meaning |
| :--- | :--- |
| **Raw field** | Key in `RawListing.payload` or a structured detail payload |
| **Type** | Observed JSON/HTML type |
| **Mapped to** | `PropertyEntity` / `InvestmentProfile` field, or `raw only` |
| **Notes** | Normalization or reliability notes |

“Raw only” fields are intentionally retained for follow-up mapping and audit; they are not exposed
verbatim by the REST API.

## 4. API projection

The API deliberately exposes a **small frontend contract**, not the full domain entity:

- `GET /api/properties` and `POST /api/scan` return slim summaries (16 top-level keys: `id`,
  `source`, `external_id`, `title`, `property_type`, `price`, `surface`, `price_per_sqm`, `city`,
  `postal_code`, `url`, `rooms`, `bedrooms`, `energy_grade`, `images`, `created_at`).
- `GET /api/properties/{id}` and `POST /api/properties/{id}/enrich` return the full detail schema
  with charges, layout/energy flags, features, description, `photos_count`, and the nested
  `investment` block (fees, copropriété, energy, structure, amenities, location, contact, price
  history). Raw portal payloads stay in backend storage.

See [`../api/rest-contract.md`](../api/rest-contract.md). Raw payloads and non-exposed domain fields
stay in backend storage.

## 5. Change checklist

When a portal changes:

- [ ] Capture a fresh sample response/card/detail page and update the adapter fixtures.
- [ ] Update `fetch_raw_listings` / `parse_detail_html` so new fields are preserved.
- [ ] Update `map_raw_listing` / `apply_detail` if a mapped field changed.
- [ ] Update the source document’s endpoints, filters, detail fields, and field inventory tables.
- [ ] Run the adapter tests, the full suite, `ruff`, and `mypy`.
