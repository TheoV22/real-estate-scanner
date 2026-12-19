# ParuVendu — Source Contract

| | |
| :--- | :--- |
| **Adapter** | `backend/src/adapters/scrapers/paruvendu.py` (`ParuVenduAdapter`) |
| **Transport** | Server-rendered HTML search pages + one detail page per enriched listing (BeautifulSoup) |
| **Raw store** | `data/raw/paruvendu.jsonl` |
| **Status** | Verified live for Lille (`59000`); detail pages verified live and stored as structured extraction |
| **Pagination** | `p=1..10` (30 cards/page, `MAX_PAGES = 10`) |
| **Detail enrichment** | `GET <stored detail URL>`, structured JSON only; 3.0 s delay per detail request; stop source on captcha/throttling |

> [!IMPORTANT]
> ParuVendu detail pages are sensitive to bursts and may redirect to a captcha. The adapter never
> fetches details inline during a scan. `EnrichListingsUseCase` (`make enrich`) runs a separate,
> capped batch (default 20/run), waits 3 s between actual requests, stops that source on a
> `PortalBlockedError`, and keeps enrichment already persisted. Detail pages are parsed into a
> compact structured JSON fingerprint (`detail_payload`) — the ~300 KB HTML is **never stored**.

---

## 1. Endpoints

| Purpose | Method | URL | Query params |
| :--- | :--- | :--- | :--- |
| Search | `GET` | `https://www.paruvendu.fr/immobilier/vente/{slug}/` | `lo=<postal_code>`, optional `p=<page>` |
| Detail | `GET` | `<raw listing url from the search card>` | — |

`{slug}` is the type slug: `appartement`, `maison`, or `immeuble`. The adapter queries each
supported type in turn, splitting `limit` as `ceil(limit / number_of_types)` when multiple types
are requested (or one full `limit` for a single type).

---

## 2. Retrieval filters

| Scanner criterion | Portal support | Wire field | Notes |
| :--- | :--- | :--- | :--- |
| `postal_codes` | ✅ Location code only | `lo` | Only the first postal code is used per call; 5 digits required |
| `city` | ❌ Requires a postal code | — | With no postal code the adapter returns `[]` |
| `property_type` | ✅ Path slug | `{slug}` | `appartement`, `maison`, `immeuble` |
| `min_price` / `max_price` | ❌ Not sent | — | Filtered client-side after mapping |
| `min_surface` | ❌ Not sent | — | Filtered client-side after mapping |
| `limit` | ✅ Page cap | page loop | Stops once mapped in-scope listings reach `limit` |
| Rooms, bedrooms, energy | ❌ Not supported by URL | — | Mapped from cards, not filtered |

The adapter validates the mapped `city`/department against the postal code and applies the
criteria post-filter; the use case re-applies `ScanFilter.matches_listing`.

### Why the postal-code guard matters

ParuVendu cards display `City (59)` — the department, not the exact `59000`. The adapter therefore:

1. sends `lo=59000` to scope the search,
2. checks the parsed department (`59`) against the postal code's department,
3. assigns the search postal code to the mapped entity,
4. rejects any card whose department disagrees.

---

## 3. Raw payload structure

`fetch_raw_listings` parses each `div.blocAnnonce` card and returns one `RawListing` per card. The
summary payload is a structured extraction of everything observable on the card (including raw HTML
snippets and attributes), because there is no JSON payload to preserve.

```text
RawListing
├── source        = "paruvendu"
├── external_id   = card["data-id"]
├── url           = extracted absolute ad URL (used by detail enrichment)
├── payload       = {
│     "card_id", "url", "title", "h3_text", "h3_html",
│     "card_html", "card_text", "card_attributes", "data_attributes",
│     "anchors": [{"href", "title", "text"}],
│     "property_type", "raw_property_type", "price_text", "price",
│     "surface", "city", "parsed_department", "search_postal_code", "department",
│     "rooms", "bedrooms", "energy_grade", "energy_consumption",
│     "published_at", "contact_type", "description", "images"
│   }
└── detail fields (after enrichment pass)
    ├── detail_payload = {
    │     "title", "description", "reference",
    │     "updated_at", "published_at", "fees_charged_to",
    │     "copro": {
    │       "is_coprop", "lots_count", "annual_charges",
    │       "has_procedure", "procedure_details"
    │     },
    │     "characteristics": { ...structure, diagnostics, amenities, equipment... },
    │     "energy": { "grade", "consumption", "ghg_grade", "ghg_emission", "dpe_date" },
    │     "contact": { "agency_name", "seller_type", "has_phone", "has_email" },
    │     "images": ["https://img.paruvendu.fr/media_ext/..."],
    │     "has_georisques_mention": bool
    │   }
    ├── detail_fetched_at     = ISO UTC timestamp
    └── detail_schema_version = "1.0.0"
```

Cards without `data-id` or an `<h3>` are skipped entirely (no stable identity). Present cards are
always persisted raw, even if they later fail mapping. A later summary refresh preserves the latest
stored structured `detail_payload` in the JSONL repository.

---

## 4. Field inventory (observed)

### Summary payload (`payload`)

| Raw payload key | Type | Mapped to | Notes |
| :--- | :--- | :--- | :--- |
| `card_id` | `str` | `external_id`, `id` (`paruvendu-{id}`) | From `data-id` |
| `url` | `str` | `url`, `investment.detail_url` | From `<a href>` or base64 `data-o`; absolutized |
| `title` | `str` | `title` | `h3` text with `²` normalized |
| `h3_text` | `str` | used by mapper | Title source |
| `h3_html` | `str` HTML | raw only | Full `<h3>` markup |
| `card_html` | `str` HTML | raw only | Full card markup for re-parsing |
| `card_text` | `str` | raw only | Whitespace-normalized visible text |
| `card_attributes` | `dict[str,str]` | raw only | Every attribute on `div.blocAnnonce` |
| `data_attributes` | `dict[str,str]` | raw only | Subset of `data-*` attributes |
| `anchors[]` | `list[{href,title,text}]` | raw only | Every `a[href]` in the card |
| `property_type` | `str` | `property_type` | From title/URL; `apartment`/`house`/`building` |
| `raw_property_type` | `str` | `raw_property_type` | Leading word of `h3` |
| `price_text` | `str` | raw only | Displayed price label, e.g. `389 000 €` |
| `price` | `float` | `price.amount` | Required > 0 |
| `surface` | `float` | `surface.square_meters` | Required > 0 |
| `city` | `str` | `city` | From `m² <city> (<dept>)`; fallback `"France"` |
| `parsed_department` | `str` | guard only | Department in card label |
| `search_postal_code` | `str` | `postal_code` | The `lo` value used for the search |
| `department` | `str` | `department` | Derived from search postal code |
| `rooms` | `int` | `rooms`, `investment.rooms` | From `N pièces` pill |
| `bedrooms` | `int` | `bedrooms`, `investment.bedrooms` | From `N chambres` pill |
| `energy_grade` | `str` | `energy_grade`, `investment.energy_grade` | From `NoteEnerg_X` class |
| `energy_consumption` | `float` | `energy_consumption`, `investment.energy_consumption` | kWh/m²/yr |
| `published_at` | ISO `str` | `published_at` | Card date `DD/MM/YYYY` converted |
| `contact_type` | `str` | `contact_type`, `investment.seller_type` | `agency` or `private` from pro link / wording |
| `description` | `str` | `description` | Card paragraph text, HTML cleaned |
| `images` | `list[str]` | `images` | `img.paruvendu.fr/media_ext/...` URLs, including JS-embedded |

### Detail payload (`detail_payload`)

| Detail key / selector | Type | Mapped to | Notes |
| :--- | :--- | :--- | :--- |
| `#txtAnnonceTrunc` / meta description | `str` | `description` | Full detail text preferred over card text |
| `h1` | `str` | `title` | Detail title |
| `Réf. annonce ParuVendu ...` | `str` | `investment.reference` | |
| `Mise à jour DD/MM/YYYY à HH:MM` | ISO `str` | `updated_at` | Also mapped into profile provenance context |
| `Publication ...` | ISO `str` | `published_at` | When present |
| `Honoraires à la charge du ...` | `str` | `fees_charged_to` | Normalized `seller`/`purchaser` |
| `Bien En copropriété`, `Nombre de lots de la copropriété`, `Montant moyen des Charges annuelles`, `Procédure sur le Syndicat des copropriétaires` | mixed | `investment.is_coprop`, `coprop_lots_count`, `coprop_annual_charges`, `charges_monthly`, `coprop_has_procedure`, `coprop_procedure_details` | Monthly = annual / 12 |
| `characteristics.surface`, `land_surface` | `float` | `investment` + summary surface | |
| `characteristics.rooms`, `bedrooms`, `bathrooms`, `shower_rooms`, `toilets`, `floor`, `construction_year` | `int` | matching `investment.*` | From `li` characteristic pairs / text |
| `characteristics.exposure`, `heating`, `condition` | `str` | `investment.exposure`, `heating_type`, `building_condition` | Condition text also drives `work_to_do` |
| `characteristics.has_elevator`, `has_balcony`, `has_terrace`, `has_garden`, `has_parking`, `has_garage`, `has_cellar`, `is_furnished`, `has_pool`, `has_air_conditioning`, `is_duplex`, `has_fiber` | `bool` | matching `investment.*` + entity features | Unknown stays `None` |
| `characteristics.balcony_surface`, `terrace_surface`, `garden_surface`, `parking_places` | `float`/`int` | matching `investment.*` | |
| `.DPE_consEnerNote` (`NoteEnerg_*`), `.DPE_effSerreNote`, `.DPE_greyPadd` | mixed | `energy.grade`, `energy.consumption`, `energy.ghg_grade`, `energy.ghg_emission`, `energy.dpe_date` | kWh/m²/yr and kg CO₂/m²/yr when parsed |
| `contact` from pro/private links and contact blocks | `object` | `investment.agency_name`, `seller_type`, `has_contact_email`, `has_contact_phone` | |
| `img.paruvendu.fr/media_ext/...` | `list[str]` | `images` | Full gallery, including lazy/JS images |
| `georisques` mention | `bool` | `investment.has_georisques_mention` | |

### Fields with no mapping

Any additional card markup or JS state beyond the structured summary/detail keys is not preserved
once the HTML is discarded. Unrecognized detail-page text stays out of storage by design to keep
detail payloads compact and auditable.

---

## 5. Normalization notes

- **Energy**: summary cards expose the letter class and consumption; detail extraction adds GES
  class/emission and DPE date when present.
- **Contact type**: summary uses a `/immobilier/pro/` link or agency wording ⇒ `agency`, explicit
  private wording (`particulier`) ⇒ `private`. Detail extractor refines agency name/contact flags.
- **Images**: summary captures both `<img src>` and URLs embedded in inline `<script>` (lazy
  loading); detail enrichment can replace/augment with the full `media_ext` gallery.
- **Price display**: a trailing `*` (fees noted) is stripped; numeric parsing accepts spaces.
- **Deduplication**: by `data-id` within a run.
- **Politeness / resumability**: 3 s delay between actual detail requests, default batch 20 per
  source, 7-day freshness TTL, and immediate source stop on captcha/throttling.
- **Cards missing price or surface** remain in the raw store but map to `None`.
