# REST API Contract

Base URL: `http://localhost:8000` · OpenAPI UI: `/docs` · OpenAPI JSON: `/openapi.json`
Content type: `application/json` (except the Excel export).

> This document is the frontend/backend contract. Any change to a payload, field, or status code
> requires updating this file, `backend/src/adapters/api/schemas.py`, the API tests, and
> `frontend/src/types/property.ts` in the same change.

---

## 1. Conventions

- Resource paths are plural nouns under `/api`.
- Filtering uses query parameters; pagination uses `limit` + `offset`.
- Responses are mapped explicitly from domain entities via `from_entity(...)`.
- Errors use FastAPI's standard shape: `{"detail": <string | validation array>}`.
- CORS is permissive in local development only; no authentication is implemented yet.

| Status | Meaning |
| :--- | :--- |
| `200` | Success |
| `404` | Resource or file not found |
| `422` | Query/body validation failure |

> Upstream portal failures are **not** propagated as HTTP errors. Each failing source is logged
> server-side and skipped; `POST /api/scan` still returns `200` with partial or empty results.

---

## 2. Service Endpoints

### `GET /`

Service discovery payload.

```json
{
  "message": "Real Estate Scanner API is active.",
  "docs": "/docs",
  "frontend": "http://localhost:3000",
  "health": "/api/health"
}
```

### `GET /api/health`

```json
{ "status": "ok", "app": "real-estate-scanner" }
```

---

## 3. Properties

### `GET /api/properties`

| Query param | Type | Default | Constraints |
| :--- | :--- | :--- | :--- |
| `city` | string | `null` | Exact, case-insensitive city match |
| `postal_codes` | string[] | `null` | Repeatable (`?postal_codes=59000&postal_codes=59800`); matches by 5-digit code |
| `min_price` | number | `null` | `>= 0` |
| `max_price` | number | `null` | `>= 0` |
| `min_surface` | number | `null` | `>= 0` |
| `deal_score` | string | `null` | `EXCELLENT` / `HIGH_YIELD` / `FAIR` / `OVERPRICED` / `UNKNOWN` |
| `limit` | integer | `100` | `1..500` |
| `offset` | integer | `0` | `>= 0` |

Response: `PropertyResponseSchema[]` (see §5). `200` with `[]` when nothing matches.

> Location filtering is global: any `city` and/or `postal_codes` may be requested. The bundled
> dashboard currently queries Lille only: `?postal_codes=59000&postal_codes=59800`.

### `GET /api/properties/{property_id}`

- `200` → `PropertyResponseSchema`
- `404` → `{"detail": "Property <id> not found"}`

### `GET /api/properties/export/excel`

- `200` → binary `.xlsx` (`application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`)
- `404` → `{"detail": "No Excel data file found"}` when `data/properties.xlsx` is absent

---

## 4. Scanner

### `POST /api/scan`

Request body (`ScanRequestSchema`):

| Field | Type | Default | Constraints |
| :--- | :--- | :--- | :--- |
| `city` | string \| null | `null` | Target French city |
| `postal_codes` | string[] \| null | `null` | Each item must match `^\d{5}$`; the scan queries every code |
| `min_price` | number \| null | `null` | `>= 0` |
| `max_price` | number \| null | `null` | `>= 0` |
| `min_surface` | number \| null | `null` | `>= 0` |
| `property_type` | string \| null | `null` | e.g. `apartment`, `house` |
| `limit` | integer | `30` | `1..100` |

> No location is implied by default. The dashboard scans Lille with
> `{"postal_codes": ["59000", "59800"]}` (no `city` field); the use case expands a multi-code
> filter into one source fetch per postal code.
>
> **Strict scope:** when `postal_codes` is non-empty, listings whose postal code does not match are
> discarded before evaluation and persistence. `scanned_count` and `new_properties` therefore only
> contain in-scope listings. Portal-side filtering is best-effort; the post-fetch filter is
> authoritative. No mock or fabricated listings are returned.

Response (`ScanResponseSchema`):

```json
{
  "scanned_count": 40,
  "new_count": 12,
  "duplicate_count": 28,
  "high_yield_count": 3,
  "new_properties": [ /* PropertyResponseSchema[] */ ]
}
```

> **Detail enrichment is out of band.** `POST /api/scan` only fetches summary listings; it never
> requests detail pages. Run `make enrich` (or `scripts/enrich.py`) to enrich persisted rows from
> structured detail payloads. Enriched data becomes visible through `GET /api/properties` and
> `GET /api/properties/{id}` in the nested `investment` block after the pass completes.

### `GET /api/benchmarks`

Static benchmark map used by the valuation engine:

```json
{
  "prices_per_sqm": { "paris": 10000.0, "lyon": 4500.0, "lille": 3500.0, "default": 3000.0 },
  "rents_per_sqm": { "paris": 32.0, "lyon": 16.5, "lille": 14.5, "default": 11.5 }
}
```

---

## 5. `PropertyResponseSchema`

The API exposes **only the fields consumed by the frontend** (see ADR-0004 and ADR-0005). The
richer domain entity (`InvestmentProfile` included), raw portal payloads, and unmapped fields stay
in backend storage and are not part of this contract verbatim.

| Group | Fields |
| :--- | :--- |
| Identity | `id`, `source`, `external_id`, `title`, `url` |
| Type & price | `property_type`, `price`, `surface`, `price_per_sqm` |
| Location | `city`, `postal_code` |
| Layout | `rooms`, `bedrooms` |
| Content | `description`, `energy_grade`, `images` |
| Meta | `valuation`, `investment`, `created_at` |

Exactly these 19 top-level keys are returned (the original 18 plus the additive nested
`investment` block); add a field only together with its frontend usage.

`valuation` (`ValuationResponseSchema | null`):

```json
{
  "estimated_market_price_per_sqm": 3500.0,
  "estimated_gross_yield": 6.2,
  "deal_score": "HIGH_YIELD",
  "discount_percentage": 12.5,
  "is_attractive": true
}
```

### `investment` (`InvestmentResponseSchema`)

`investment` is always present as an object (all nested values may be `null` or default enums when
the listing has only summary data). It is populated from summary mapping and optionally enriched by
the out-of-band detail pass (`make enrich`).

| Group | Fields |
| :--- | :--- |
| Provenance & references | `detail_fetched_at`, `detail_url`, `reference`, `mandate_reference`, `is_exclusive` |
| Transaction costs & history | `price_without_fees`, `agency_fees`, `agency_fee_percentage`, `fees_charged_to`, `notary_fees`, `notary_fees_payer`, `charges_monthly`, `coprop_annual_charges`, `coprop_charges_per_lot`, `property_tax_annual`, `price_reduced`, `price_history` |
| Co-ownership | `is_coprop`, `coprop_lots_count`, `coprop_occupied_lots_count`, `coprop_has_procedure`, `coprop_procedure_details`, `coprop_syndic_name` |
| Energy & diagnostics | `energy_grade`, `energy_consumption`, `ghg_grade`, `ghg_emission`, `dpe_date`, `energy_cost_annual_min`, `energy_cost_annual_max`, `energy_cost_reference_year`, `heating_type`, `work_to_do` |
| Structure & amenities | `carrez_surface`, `land_surface`, `rooms`, `bedrooms`, `bathrooms`, `shower_rooms`, `toilets`, `floor`, `total_floors`, `construction_year`, `building_condition`, `exposure`, `has_elevator`, `has_balcony`, `balcony_surface`, `has_terrace`, `terrace_surface`, `has_garden`, `garden_surface`, `has_parking`, `parking_places`, `has_garage`, `has_cellar`, `is_furnished`, `has_pool`, `has_air_conditioning`, `is_duplex`, `is_studio`, `has_fiber`, `has_georisques_mention` |
| Location & contact | `latitude`, `longitude`, `neighborhood`, `proximity`, `is_address_exact`, `agency_name`, `agency_city`, `seller_type`, `has_contact_email`, `has_contact_phone` |

- `energy_grade` uses `A`–`G` or `UNKNOWN`; `ghg_grade` uses `A`–`G` or `UNKNOWN`.
- `heating_type` is one of `INDIVIDUAL_ELECTRIC`, `INDIVIDUAL_GAS`, `COLLECTIVE_GAS`,
  `COLLECTIVE_ELECTRIC`, `HEAT_PUMP`, `OTHER`, `UNKNOWN`.
- `building_condition` is one of `NEW`, `GOOD`, `TO_RENOVATE`, `UNKNOWN`.
- `proximity` is a list of normalized tokens (`metro`, `tram`, `bus`, `train`, `school`, `shop`,
  `park`, `seaside`, `calm`, `road`, ...).
- `price_history` items:

```json
{
  "price": 214000.0,
  "date": "2026-10-01T00:00:00Z",
  "variation": "BAISSE",
  "delta_amount": -6000.0,
  "delta_percentage": -2.7
}
```

### Representative response

```json
{
  "id": "bienici-123",
  "source": "bienici",
  "external_id": "123",
  "title": "Appartement 3 pièces Lille Centre",
  "property_type": "apartment",
  "price": 250000.0,
  "surface": 65.0,
  "price_per_sqm": 3846.15,
  "city": "Lille",
  "postal_code": "59000",
  "url": "https://www.bienici.com/annonce/123",
  "rooms": 3,
  "bedrooms": 2,
  "description": "Appartement lumineux...",
  "energy_grade": "C",
  "images": [],
  "valuation": {
    "estimated_market_price_per_sqm": 3500.0,
    "estimated_gross_yield": 5.9,
    "deal_score": "HIGH_YIELD",
    "discount_percentage": -9.89,
    "is_attractive": true
  },
  "investment": {
    "detail_fetched_at": "2026-12-19T10:00:00Z",
    "detail_url": "https://www.bienici.com/annonce/123",
    "reference": "REF-42",
    "is_coprop": true,
    "coprop_lots_count": 24,
    "coprop_annual_charges": 720.0,
    "charges_monthly": 60.0,
    "energy_grade": "C",
    "energy_consumption": 180.0,
    "ghg_grade": "D",
    "ghg_emission": 30.0,
    "heating_type": "INDIVIDUAL_GAS",
    "building_condition": "GOOD",
    "rooms": 3,
    "bedrooms": 2,
    "price_history": [],
    "proximity": ["metro", "shop"]
  },
  "created_at": "2026-01-01T10:00:00Z"
}
```

The example omits `null`-valued investment keys for readability, but every key listed above is
serialized. `valuation` is `null` when a listing has not been evaluated (e.g. persisted before
evaluation). `energy_grade` is `"UNKNOWN"` when the portal does not provide it. `rooms` and
`bedrooms` at top level are `null` when absent.

---

## 6. Error Examples

```json
{ "detail": "Property 123 not found" }
```

```json
{
  "detail": [
    { "loc": ["query", "limit"], "msg": "Input should be less than or equal to 500", "type": "less_than_equal" }
  ]
}
```
