# Notaires — Source Contract

| | |
| :--- | :--- |
| **Adapter** | `backend/src/adapters/scrapers/notaires.py` (`NotairesAdapter`) |
| **Transport** | Public JSON API (`immobilier.notaires.fr`) |
| **Raw store** | `data/raw/notaires.jsonl` |
| **Status** | Verified live for Lille (`59000`) |
| **Detail enrichment** | `GET .../annonces/v1/annonces/{id}`, complete JSON stored in `detail_payload`; 10 s delay per detail request |
| **Pagination** | Offset-based, 100 rows/page (`PAGE_SIZE = 100`) |

---

## 1. Endpoints

| Purpose | Method | URL | Query params |
| :--- | :--- | :--- | :--- |
| Location lookup | `GET` | `https://www.immobilier.notaires.fr/pub-services/geo-consultation/v1/localites/suggestion` | `suggestion=<postal_code or city>&size=10` |
| Sale search | `GET` | `https://www.immobilier.notaires.fr/pub-services/inotr-www-annonces/v1/annonces` | see below |
| Annonce detail | `GET` | `https://www.immobilier.notaires.fr/pub-services/inotr-www-annonces/v1/annonces/{external_id}` | — |

### Location resolution

The suggestion endpoint returns `{"type": "LOCALITE", "valeur": "<id>", "label": "LILLE (59000)"}`.
For a postal code, the adapter keeps labels ending in `(<code>)`. For a city, it strips the postal
suffix and matches the city name case-insensitively. The `valeur` IDs are joined into `localites`.

### Search request

| Param | Value |
| :--- | :--- |
| `offset` | `(page - 1) * 100` |
| `page` | 1-based page number |
| `parPage` | `100` |
| `perimetre` | `0` |
| `typeBiens` | Comma-separated `APP`, `MAI`, `IMM` (or the requested one) |
| `typeTransactions` | `VENTE` |
| `localites` | Comma-separated location IDs |

The response is a JSON object:

```json
{
  "annonceResumeDto": [ { "annonceId": 2108094, "prixAffiche": 205000, ... } ],
  "page": 1,
  "nbPages": 3,
  "nbTotalAnnonces": 247
}
```

---

## 2. Retrieval filters

| Scanner criterion | Portal support | Wire field | Notes |
| :--- | :--- | :--- | :--- |
| `postal_codes` | ✅ Location ID(s) | `localites` | Resolved via `suggestion`; first code used for lookup |
| `city` | ✅ Location ID(s) | `suggestion` | Only when no postal code is supplied |
| `property_type` | ✅ Type code | `typeBiens` | `APP` / `MAI` / `IMM`; other types return `[]` |
| Transaction | ✅ Sale only | `typeTransactions: "VENTE"` | |
| `min_price` / `max_price` | ❌ Not sent | — | Filtered client-side after mapping |
| `min_surface` | ❌ Not sent | — | Filtered client-side after mapping |
| `limit` | ✅ Page loop cap | `page`, `parPage` | Stops once mapped in-scope rows reach `limit` |
| Rooms, bedrooms, energy | ❌ Not supported by API | — | Mapped from rows, not filtered |

Rows are filtered for `statut == "LIGNE"` (online), `typeTransaction == "VENTE"`, and
`viager != "OUI"` (viager sales are excluded). The use case re-applies
`ScanFilter.matches_listing`.

---

## 3. Raw payload structure

`fetch_raw_listings` stores each **complete sale row** verbatim plus the search context that
produced it:

```text
RawListing
├── source        = "notaires"
├── external_id   = str(row["annonceId"]) (fallback row["id"])
├── url           = row["urlDetailAnnonceFr"]
├── payload       = {
│     "row":    <complete row dict from annonceResumeDto>,
│     "search": {
│       "localites", "typeBiens", "typeTransactions",
│       "page", "parPage", "nbPages", "nbTotalAnnonces"
│     }
│   }
└── detail fields (after enrichment pass)
    ├── detail_payload        = <complete annonce detail JSON dict>
    ├── detail_fetched_at     = ISO UTC timestamp
    └── detail_schema_version = "1.0.0"
```

Rows without an `annonceId`/`id` are skipped (no stable identity). Every identifying row is persisted
raw even when it cannot be mapped — notably rows missing a positive `surface` (~20% of sampled
Lille rows) and viager/other transaction rows.

---

## 4. Field inventory (observed)

| Raw field | Type | Mapped to | Notes |
| :--- | :--- | :--- | :--- |
| `annonceId` | `int` | `external_id`, `id` (`notaires-{id}`) | Fallback `id` |
| `id` | `int` | raw only | Internal row ID |
| `dateCreation` | ISO `str` | `published_at` | |
| `statut` | `str` | guard | Only `LIGNE` mapped |
| `reference` | `str` | `extra_attributes.reference` | Agency study reference |
| `prixAffiche` | `float` | `price.amount` | Required > 0 |
| `prixTotal` | `float` | `extra_attributes.prix_total` | Raw only in API |
| `emoluments` | `float` | `extra_attributes.emoluments` | Raw only in API |
| `pourcentageEmoluments` | `float` | `extra_attributes.pourcentage_emoluments` | |
| `redevableEmoluments` | `str` | `extra_attributes.redevable_emoluments` | e.g. `ACQUEREUR` |
| `surface` | `float` | `surface.square_meters` | Required > 0 |
| `surfaceTerrain` | `float` | `land_surface` | Non-positive becomes `None` |
| `localiteNom` | `str` | `city` fallback | Used when `communeNom` absent |
| `codePostal` | `str` | `postal_code` | Canonical 5 digits; scope gate |
| `inseeCommune` | `str` | `insee_code` | |
| `communeNom` | `str` | `city` | Preferred over `localiteNom` |
| `quartierNom` | `str` | `neighborhood` | |
| `inseeDepartement` | `str` | `department` | Fallback derived from postal code |
| `regionNom` | `str` | `region` | Raw-only in API |
| `typeTransaction` | `str` | guard | Only `VENTE` mapped |
| `typeBien` | `str` | `property_type` | `APP` ⇒ apartment, `MAI` ⇒ house, `IMM` ⇒ building; others skipped |
| `nbPieces` | `int` | `rooms` | Falls back to `T<n>` / `TYPE <n>` in description |
| `nbChambres` | `int` | `bedrooms` | Non-positive becomes `None` |
| `descriptionFr` | HTML `str` | `description` | HTML cleaned to text |
| `viager` | `str` | guard | `OUI` rows skipped |
| `ancienNeuf` | `str` | `building_condition`, `extra_attributes` | `NEUF` ⇒ `new` |
| `urlDetailAnnonceFr` | `str` | `url` | Fallback built from `annonceId` |
| `urlPhotoPrincipale` | `str` | `images` | Single main photo |
| `variation` | `str` | `extra_attributes.variation` | e.g. `BAISSE` |
| `nbPhoto` | `int` | `extra_attributes.nb_photo` | Photo count shown before detail fetch |

### Fields with no summary mapping

Any other keys returned in `annonceResumeDto` (e.g. agency, energy, land details, coordinates) are
preserved in `payload["row"]` but not mapped from the summary. Detail enrichment below fills the
richer investment data from the annonce detail endpoint.

### Detail enrichment (`detail_payload`)

`fetch_detail` requests the annonce JSON and stores it verbatim. `apply_detail` maps the
following observed structures into `InvestmentProfile`:

| Detail field | Type | Mapped to | Notes |
| :--- | :--- | :--- | :--- |
| `vente.reference` | `str` | `investment.reference` | |
| `vente.emoluments` | `float` | `investment.notary_fees` | |
| `vente.redevableEmoluments` | `str` | `investment.notary_fees_payer` | Normalized `purchaser`/`seller` |
| `vente.exclusivite` | `bool/str` | `investment.is_exclusive` | `OUI`/`NON` |
| `vente.descriptions[].descLongue/descCourte` | HTML `str` | entity `description` | Cleaned; longest non-empty wins |
| `vente.multimedias[]` | `list` | entity `images` | Prefers `xga`→`vga`→`qvga`→`qqvga`→`url` |
| `vente.historiques[]` | `list` | `investment.price_history` | `prix`, `date`, `variation`, `deltaPrix`, `pourcentage`; sets `price_reduced` when any `BAISSE` |
| `bien.copropriete` (or nested) | `object` | `investment.is_coprop`, `coprop_lots_count`, `coprop_has_procedure`, `coprop_syndic_name`, `coprop_annual_charges`, `charges_monthly` | Monthly = annual / 12; description fallback |
| `bien.appartement` / `bien.maison` / property subobject | `object` | Structure, diagnostics and amenity profile | Keys observed: `surfaceCarrez`, `nbPieces`, `nbChambres`, `nbSdb`, `nbSde`, `nbWc`, `etage`, `nbEtages`/`nbNiveaux`, `ascenseur`, `balcon`, `terrasse`, `jardin`, `cave`, `stationnement`, `nbStationnements`, `piscine`, `fibre`, `etat`, `chauffage`, `exposition`, `consommationClasse`, `consommation`, `emissionGesClasse`, `emissionGes`, `dateRealisationDpe`, `depensesEnergieMin/Max/Annee`, `taxeFonciere`; location flags `checkMetro/Tram/Bus/Gare/Ecole/Commerce` stay raw-only |
| `contact.raisonSociale/ville/mail/telephone` | `str` | `investment.agency_name`, `agency_city`, `has_contact_email`, `has_contact_phone` | `seller_type` set to `"notaire"` |
| `bien.*` feature flags | `str` | `investment.has_*` / entity `features` | `OUI`/`NON` normalized; extra tags include pool, air conditioning, fiber, etc. |

---

## 5. Normalization notes

- **Rooms**: `nbPieces` is often `0` on notaires rows; the summary mapper then extracts
  `T<n>`/`TYPE <n>` from the first 240 characters of `descriptionFr`. Detail values are preferred
  when present and positive.
- **Photos**: the summary maps only `urlPhotoPrincipale`; `nbPhoto` records how many exist. Detail
  enrichment replaces/augments with the complete `vente.multimedias` gallery.
- **Condition**: `ancienNeuf == "NEUF"` marks `new` from summary; detail `etat` plus text keywords
  refine `building_condition` and `work_to_do`.
- **Detail politeness**: the enrichment pass waits 10 s between actual detail requests, caps the
  batch per source (default 20/run), skips fresh entries for 7 days, and stops the source on a
  blocked response while keeping already persisted enrichment.
- **Postal code scope** is enforced on `codePostal`; the location lookup is a hint, the domain gate
  is authoritative.
- **Rows missing price or surface**, viager rows, and non-sale/offline rows stay in the raw store
  but map to `None`.
