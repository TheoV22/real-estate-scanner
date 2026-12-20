# Bien'ici — Source Contract

| | |
| :--- | :--- |
| **Adapter** | `backend/src/adapters/scrapers/bienici.py` (`BienIciAdapter`) |
| **Transport** | Public JSON API (no HTML scraping) |
| **Raw store** | `data/raw/bienici.jsonl` |
| **Status** | Verified live for Lille (`59000`, `59800`) |
| **Detail enrichment** | `GET realEstateAd.json?id={id}`, structured JSON stored in `detail_payload`; 0.5 s delay per detail request |
| **Pagination** | Offset-based, 100 ads/page max (`MAX_PAGE_SIZE`) |

---

## 1. Endpoints

| Purpose | Method | URL | Query params |
| :--- | :--- | :--- | :--- |
| Location lookup | `GET` | `https://res.bienici.com/suggest.json` | `q=<postal_code or city>` |
| Ad search | `GET` | `https://www.bienici.com/realEstateAds.json` | `filters=<json>&extensionType=extendedIfNoResult` |
| Ad detail | `GET` | `https://www.bienici.com/realEstateAd.json` | `id=<external_id>` |

### Location resolution

`suggest.json` returns a list of location items. For a postal code, the adapter prefers an item
with `type == "city"` whose `postalCodes` contains the code, then any item whose `postalCodes`
contains it, and takes its `zoneIds`. For a city, it matches `name` case-insensitively. No zone
IDs means no search request and an empty result (never a fabricated location).

### Search request

The `filters` query parameter is a compact JSON object:

```json
{
  "size": 100,
  "from": 0,
  "filterType": "buy",
  "propertyType": ["building", "flat", "house"],
  "page": 1,
  "sortBy": "publicationDate",
  "sortOrder": "desc",
  "onTheMarket": [true],
  "zoneIdsByTypes": {"zoneIds": ["-58404"]},
  "maxPrice": 300000,
  "minPrice": 100000,
  "minArea": 30
}
```

`size` is `min(limit, 100)`, `from` advances by `size` while `from < total` and until `limit` is
reached. Sorting is always `publicationDate` descending.

---

## 2. Retrieval filters

| Scanner criterion | Portal support | Wire field | Notes |
| :--- | :--- | :--- | :--- |
| `postal_codes` / `city` | ✅ Exact `zoneIds` | `zoneIdsByTypes.zoneIds` | Resolved via `suggest.json` |
| `property_type` | ✅ `flat`, `house`, `building` | `filterType` / `propertyType` | Other types fall back to all three |
| `min_price` | ✅ Integer EUR | `minPrice` | Omitted when `None`/`0` |
| `max_price` | ✅ Integer EUR | `maxPrice` | Omitted when `None`/`0` |
| `min_surface` | ✅ Integer m² | `minArea` | Omitted when `None`/`0` |
| `limit` | ✅ Page size / cap | `size`, `from` | Hard cap in adapter loop |
| `max_surface`, rooms, energy | ❌ Not sent | — | Filtered client-side after mapping |
| Transaction | ✅ Buy only | `filterType: "buy"` | `adType` `buy` / `prestige` accepted |

The adapter also post-filters each ad: `propertyType` in `flat|house|building`, `adType` in
`buy|prestige`, `postalCode` matches the requested scope, and IDs are deduplicated. The use case
re-applies `ScanFilter.matches_listing` authoritatively.

---

## 3. Raw payload structure

`fetch_raw_listings` stores **each complete ad object** from `realEstateAds[]` verbatim in
`RawListing.payload`. No key is added, renamed, or dropped.

```text
RawListing
├── source        = "bienici"
├── external_id   = str(ad["id"])
├── url           = "https://www.bienici.com/annonce/{id}"
├── payload       = <complete summary ad dict>
└── detail fields (after enrichment pass)
    ├── detail_payload      = <complete detail ad JSON dict>
    ├── detail_fetched_at   = ISO UTC timestamp
    └── detail_schema_version = "1.0.0"
```

The response envelope is `{ "total": int, "realEstateAds": [ {ad}, ... ] }`. `total` drives
pagination; the ads themselves are stored in full. A later summary refresh preserves the latest
stored `detail_payload` in the JSONL repository.

---

## 4. Field inventory (observed)

The adapter reads the following keys. **Any other key present in a live response is preserved in
the raw payload but not mapped.**

| Raw field | Type | Mapped to | Notes |
| :--- | :--- | :--- | :--- |
| `id` | `str` | `external_id`, `id` (`bienici-{id}`) | Required; ads without it are skipped |
| `reference` | `str` | `extra_attributes.reference` (raw only in API) | Agency reference |
| `title` | `str` | `title` | Fallback: `"{type} à {city}"` |
| `propertyType` | `str` | `property_type` | `flat`, `house`, `building` (others filtered) |
| `adType` | `str` | `raw_property_type` (raw only) | `buy` / `prestige` accepted |
| `price` | `int` | `price.amount` | Required > 0 |
| `surfaceArea` | `float` | `surface.square_meters` | Required > 0 |
| `roomsQuantity` | `int` | `rooms` | |
| `bedroomsQuantity` | `int` | `bedrooms` | |
| `bathroomsQuantity` | `int` | `bathrooms` | |
| `toiletQuantity` | `int` | `toilets` | |
| `floor` | `int` | `floor` | |
| `floorQuantity` | `int` | `total_floors` | |
| `exposure` | `str` | `exposure` | Raw-only in API |
| `hasElevator` | `bool` | `has_elevator`, `features` | |
| `hasBalcony` | `bool` | `has_balcony`, `features` | |
| `hasTerrace` | `bool` | `has_terrace`, `features` | |
| `hasGarden` | `bool` | `has_garden`, `features` | |
| `hasCellar` | `bool` | `has_cellar`, `features` | |
| `hasParking` | `bool` | `has_parking`, `features` | Also true when parking places > 0 |
| `parkingPlacesQuantity` | `int` | `parking_places`, `has_parking` | |
| `isFurnished` | `bool` | `is_furnished`, `features` | |
| `city` | `str` | `city` | Fallback `"France"` |
| `postalCode` | `str` | `postal_code` | Canonical 5 digits; scope gate |
| `departmentCode` | `str` | `department` | Fallback derived from postal code |
| `region` | `str` | `region` | Raw-only |
| `district` | `object` | `neighborhood`, `insee_code` | `district.name` / `district.code_insee` |
| `addressKnown` | `bool` | `is_address_exact` | |
| `blurInfo.position.lat/lon` | `float` | `coordinates` | Blurred approximate position |
| `publicationDate` | ISO `str` | `published_at` | Also `publishedAt` / `date` fallbacks |
| `energyClassification` | `str` | `energy_grade` | `A`–`G` or `unknown` |
| `energyValue` | `float` | `energy_consumption` | kWh/m²/yr |
| `greenhouseGazClassification` | `str` | `ghg_grade` | |
| `greenhouseGazValue` | `float` | `ghg_emission` | kg CO₂/m²/yr |
| `heating` | `str` | `heating_type` | Normalized to enum |
| `yearOfConstruction` | `int` | `construction_year` | Raw-only in API |
| `accountType` | `str` | `contact_type` | `private` / `agency` / other |
| `adCreatedByPro` | `bool` | `contact_type` | Fallback when `accountType` absent |
| `newProperty` / `isRecent` | `bool` | `building_condition` | Either true ⇒ `new` |
| `feesChargedTo` | `str` | `agency_fees_included` | `purchaser` ⇒ true, `seller` ⇒ false |
| `agencyFeePercentage` | `float` | `agency_fee_percentage` | |
| `isInCondominium` | `bool` | `is_coprop` | Text fallback if absent |
| `propertyTax` | `float` | `property_tax_annual` | Not in sample; read when present |
| `description` | HTML `str` | `description` | HTML cleaned to text |
| `photos[]` | `list` | `images` | Items are `{url}` or `{url_photo}` or plain strings |
| `images[]` | `list` | `images` | Fallback when `photos` absent |

### Detail enrichment fields (`detail_payload`)

`fetch_detail` requests the detail ad JSON and stores it verbatim as `detail_payload` (never merged
into `payload`). `apply_detail` maps these observed keys into `InvestmentProfile`:

| Detail field | Type | Mapped to | Notes |
| :--- | :--- | :--- | :--- |
| `isInCondominium` | `bool` | `investment.is_coprop` | Text fallback from description |
| `annualCondominiumFees` | `float` | `investment.coprop_annual_charges`, `investment.charges_monthly` | Monthly value is annual / 12 |
| `condominiumLotsQuantity` | `int` | `investment.coprop_lots_count` | |
| `isCondominiumInProcedure` | `bool` | `investment.coprop_has_procedure` | |
| `condominiumDetailedProcedure` | `str` | `investment.coprop_procedure_details` | |
| `priceWithoutFees` | `float` | `investment.price_without_fees` | |
| `agencyFeePercentage` | `float` | `investment.agency_fee_percentage` | |
| `feesChargedTo` | `str` | `investment.fees_charged_to` | Normalized `purchaser`/`seller` |
| `priceHasDecreased` | `bool` | `investment.price_reduced` | |
| `isExclusiveSaleMandate` | `bool` | `investment.is_exclusive` | |
| `energyClassification` | `str` | `investment.energy_grade` | |
| `energyValue` | `float` | `investment.energy_consumption` | kWh/m²/yr |
| `energyPerformanceDiagnosticDate` | ISO `str` | `investment.dpe_date` | |
| `minEnergyConsumption` / `maxEnergyConsumption` | `float` | `investment.energy_cost_annual_min/max` | Annual energy cost range |
| `energySimulationReferenceDate` | ISO `str` | `investment.energy_cost_reference_year` | Or DPE date year |
| `greenhouseGazClassification` | `str` | `investment.ghg_grade` | |
| `greenhouseGazValue` | `float` | `investment.ghg_emission` | kg CO₂/m²/yr |
| `heating` | `str` | `investment.heating_type` | |
| `workToDo` | `bool` | `investment.work_to_do` | Also renovation text detection |
| `carrezSurface` / `surfaceCarrez` | `float` | `investment.carrez_surface` | |
| `landSurfaceArea` | `float` | `investment.land_surface` | |
| `propertyTax` | `float` | `investment.property_tax_annual` | |
| `hasElevator`, `hasBalcony`, `hasTerrace`, `hasGarden`, `hasParking`, `hasGarage`, `hasCellar`, `isFurnished`, `hasPool`, `hasAirConditioning`, `isDuplex`, `isStudio`, `hasGeorisquesMention` | `bool` | matching `investment.has_*`/`is_*` flags | Mirrored to entity/features when available |
| `balconySurfaceArea`, `terraceSurfaceArea`, `gardenSurfaceArea` | `float` | matching `investment.*_surface` | |
| `opticalFiberStatus` | `str` | `investment.has_fiber` | `deploye`/eligible ⇒ true, non/indisponible ⇒ false |
| `parkingPlacesQuantity`, `garagesQuantity` | `int` | `investment.parking_places`, `has_garage` | |
| `roomsQuantity`, `bedroomsQuantity`, `bathroomsQuantity`, `showerRoomsQuantity`, `toiletQuantity`, `floor`, `floorQuantity`, `yearOfConstruction`, `exposure` | `int`/`str` | matching `investment.*` fields | |
| `blurInfo.position.lat/lon` | `float` | `investment.latitude/longitude` | Approximate coordinates |
| `contactRelativeData` | `object` | `investment.agency_name`, `agency_city`, `seller_type`, `has_contact_email`, `has_contact_phone` | Uses display fields and address city |
| `description` / `photos` / `images` | `str` / `list` | entity `description`, `images` | Detail fills richer content |

### Fields with no mapping (raw-only candidates)

Any other key present in the live summary or nested detail ad is preserved in the raw payload but
not mapped into the domain. `features`, `coprop_lots_count`, `coprop_annual_charges`,
`coprop_has_procedure`, and `photos_count` are derived by `normalization.py` helpers from the
mapped text/flags. Scraper-inferred scoring signals (`has_renovation_potential`,
`is_entire_building`, `is_subdividable`, `keywords_detected`, `proximity`) were removed from the
domain and are no longer mapped; the underlying raw fields remain available in the payload.

---

## 5. Normalization notes

- **Postal code scope** is enforced on `postalCode` after canonicalizing to 5 digits. Requests with
  a postal code never accept another code.
- **Detail enrichment** is performed in a separate resumable pass (`make enrich`), paced at 0.5 s
  between requests and capped per source (default 20/run). Summary scans stay detail-free.
- **Coprop details** come from both summary description parsing and structured detail fields
  (`isInCondominium`, `annualCondominiumFees`, `condominiumLotsQuantity`,
  `isCondominiumInProcedure`, `condominiumDetailedProcedure`).
- **Ads missing `price`/`surfaceArea`/`id`** are still persisted raw; `map_raw_listing` returns
  `None` for them.
- **Pagination** relies on `total`; if the portal returns no ads or `offset >= total`, the loop
  stops.
