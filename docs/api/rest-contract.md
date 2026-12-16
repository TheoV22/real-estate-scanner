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

| Group | Fields |
| :--- | :--- |
| Identity | `id`, `source`, `external_id`, `schema_version`, `title`, `url` |
| Type & price | `property_type`, `price`, `surface`, `price_per_sqm` |
| Location | `city`, `postal_code`, `department`, `region`, `district`, `neighborhood`, `insee_code` |
| Layout | `rooms`, `bedrooms`, `bathrooms`, `toilets`, `floor`, `total_floors`, `has_elevator`, `construction_year`, `building_condition` |
| Financials | `charges_monthly`, `annual_charges`, `property_tax_annual`, `contact_type`, `is_private_seller` |
| Amenities | `has_balcony`, `has_terrace`, `has_garden`, `has_parking`, `has_cellar`, `is_furnished` |
| Energy | `energy_grade`, `energy_consumption`, `ghg_grade`, `ghg_emission`, `is_thermal_sieve` |
| Copropriété | `is_coprop`, `coprop_lots_count`, `coprop_occupied_lots_count`, `coprop_annual_charges`, `coprop_charges_per_lot`, `coprop_has_procedure` |
| Investment | `has_renovation_potential`, `is_entire_building`, `is_subdividable`, `keywords_detected` |
| Content | `description`, `images`, `photos_count`, `features`, `extra_attributes` |
| Meta | `valuation`, `created_at` |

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

### Representative response

```json
{
  "id": "bienici-123",
  "source": "bienici",
  "external_id": "123",
  "schema_version": "1.0.0",
  "title": "Appartement 3 pièces Lille Centre",
  "property_type": "apartment",
  "price": 250000.0,
  "surface": 65.0,
  "price_per_sqm": 3846.15,
  "city": "Lille",
  "postal_code": "59000",
  "url": "https://www.bienici.com/annonce/123",
  "rooms": 3,
  "energy_grade": "C",
  "is_private_seller": false,
  "is_thermal_sieve": false,
  "images": [],
  "valuation": {
    "estimated_market_price_per_sqm": 3500.0,
    "estimated_gross_yield": 5.9,
    "deal_score": "HIGH_YIELD",
    "discount_percentage": -9.89,
    "is_attractive": true
  },
  "created_at": "2026-01-01T10:00:00Z"
}
```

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
