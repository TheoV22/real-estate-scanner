# TAD Traceability Matrix

> Every domain invariant, architectural constraint, and API requirement maps to at least one
> enforcing test. IDs are stable; do not renumber. Update the test path when a test moves.

**Baseline**: 44 tests passing · total coverage 88% · core ≈ 97% · ports 100%.

---

## 1. Domain Invariants

| ID | Requirement / Rule | Domain Component | Enforcing Test |
| :--- | :--- | :--- | :--- |
| `INV-001` | Price must be strictly positive; zero/negative rejected | `Price` | `backend/tests/unit/test_value_objects.py::test_price_rejects_negative_or_zero`, `::test_price_valid` |
| `INV-002` | Surface must be strictly positive; zero/negative rejected | `SurfaceArea` | `backend/tests/unit/test_value_objects.py::test_surface_area_rejects_non_positive`, `::test_surface_area_valid` |
| `INV-003` | Coordinates must stay within WGS84 bounds | `Coordinates` | `backend/tests/unit/test_value_objects.py::test_coordinates_rejects_invalid_range`, `::test_coordinates_valid` |
| `INV-004` | `price_per_sqm = price / surface`, rounded to 2 decimals | `PropertyEntity.price_per_sqm` | `backend/tests/unit/test_property.py::test_property_entity_computes_price_per_sqm` |
| `INV-005` | Listings deduplicate by `external_id`; only new ones persist and alert | `ScanListingsUseCase` | `backend/tests/unit/test_scanner.py::test_scan_listings_deduplicates_and_saves_and_notifies` |
| `INV-006` | Deal score derives from discount + gross-yield thresholds | `EvaluateDealUseCase` | `backend/tests/unit/test_evaluation.py::test_evaluate_deal_high_yield_and_discount`, `::test_evaluate_deal_overpriced`, `backend/tests/unit/test_property.py::test_valuation_entity_evaluation` |
| `INV-007` | Gross yield = annual rent / price × 100 | `EvaluateDealUseCase` | `backend/tests/unit/test_evaluation.py::test_evaluate_deal_high_yield_and_discount` |
| `INV-008` | DPE grades F/G mark a thermal sieve | `PropertyEntity.is_thermal_sieve` | `backend/tests/unit/test_property.py::test_property_entity_contract_full_ml_features`, `::test_property_entity_contract_defaults` |
| `INV-009` | Private sellers are identified from contact type | `PropertyEntity.is_private_seller` | `backend/tests/unit/test_property.py::test_property_entity_standardized_contract_fields`, `::test_property_entity_contract_full_ml_features` |
| `INV-010` | Core layer has zero infrastructure imports | `backend/src/core/` | `backend/tests/unit/test_architecture_boundary.py::test_core_has_zero_infrastructure_imports` |
| `INV-011` | Annual charges derive from monthly or copro charges | `PropertyEntity.annual_charges` | `backend/tests/unit/test_property.py::test_property_entity_standardized_contract_fields` |
| `INV-012` | Ground-floor / top-floor flags derive from floor metadata | `PropertyEntity` | `backend/tests/unit/test_property.py::test_property_entity_contract_full_ml_features` |
| `INV-013` | Standardized contract exposes required + ML feature fields | `PropertyEntity` | `backend/tests/unit/test_property.py::test_property_entity_standardized_contract_fields`, `::test_property_entity_contract_full_ml_features` |
| `INV-014` | Enum normalization maps raw portal strings to domain enums | Value-object enums | `backend/tests/unit/test_value_objects.py::test_property_type`, `::test_energy_grade`, `::test_ghg_grade`, `::test_building_condition`, `::test_contact_type`, `::test_heating_type` |
| `INV-015` | Location filters match an exact (case-insensitive) city and postal codes by 5-digit set membership | `ExcelPropertyRepository._matches_filter` | `backend/tests/unit/test_excel_repository.py::test_list_properties_city_filter_is_exact`, `::test_list_properties_filters_by_postal_codes` |
| `INV-016` | A multi-postal-code scan fans out into one source fetch per code; blanks and duplicates are normalized away | `ScanFilter`, `ScanListingsUseCase._location_targets` | `backend/tests/unit/test_scanner.py::test_scan_expands_postal_codes_into_one_fetch_per_code`, `::test_scan_without_postal_codes_fetches_once`, `::test_scan_filter_normalizes_and_deduplicates_location_inputs` |

## 2. API Requirements

| ID | Requirement | Endpoint / Component | Enforcing Test |
| :--- | :--- | :--- | :--- |
| `REQ-API-001` | Root endpoint advertises docs/health/frontend links | `GET /` | `backend/tests/unit/test_api.py::test_root_endpoint` |
| `REQ-API-002` | Health endpoint reports `status: ok` | `GET /api/health` | `backend/tests/unit/test_api.py::test_health_check` |
| `REQ-API-003` | Empty repository returns an empty list | `GET /api/properties` | `backend/tests/unit/test_api.py::test_list_properties_empty` |
| `REQ-API-004` | Scan persists new listings and list returns them with valuation | `POST /api/scan` → `GET /api/properties` | `backend/tests/unit/test_api.py::test_trigger_scan_and_fetch_properties` |
| `REQ-API-005` | Missing property returns 404 | `GET /api/properties/{id}` | *(gap: add test)* |
| `REQ-API-006` | Invalid pagination/filter values return 422 | `GET /api/properties` | *(gap: add test)* |
| `REQ-API-007` | Export returns 404 when the workbook is absent | `GET /api/properties/export/excel` | *(gap: add test)* |
| `REQ-API-008` | `postal_codes` filter isolates Lille (59000 + 59800); malformed codes return 422 | `POST /api/scan`, `GET /api/properties` | `backend/tests/unit/test_api.py::test_scan_lille_and_filter_properties_by_postal_codes`, `::test_scan_rejects_malformed_postal_code` |

## 3. Persistence & Scraping

| ID | Requirement | Component | Enforcing Test |
| :--- | :--- | :--- | :--- |
| `REQ-STORE-001` | Save then retrieve preserves entities and valuation | `ExcelPropertyRepository` | `backend/tests/unit/test_excel_repository.py::test_excel_repository_save_and_retrieve` |
| `REQ-SCRAPE-001` | Bien'ici raw payloads normalize into domain entities | `BienIciAdapter` | `backend/tests/unit/test_bienici_adapter.py::test_bienici_parse_raw_ads` |
| `REQ-SCRAPE-002` | Bien'ici fallback generation and building filter work; mocks echo the requested postal code | `BienIciAdapter` | `backend/tests/unit/test_bienici_adapter.py::test_bienici_fallback_and_filter_building`, `::test_bienici_fallback_uses_requested_postal_code` |
| `REQ-SCRAPE-003` | Bien'ici serialization/ML features are preserved | `BienIciAdapter` | `backend/tests/unit/test_bienici_adapter.py::test_bienici_ml_features_and_serialization` |
| `REQ-SCRAPE-004` | PAP parsing and fallback generation work | `PapAdapter` | `backend/tests/unit/test_pap_adapter.py::test_pap_parse_raw_ads`, `::test_pap_fallback_generation` |
| `REQ-SCRAPE-005` | Logic-Immo parsing and fallback generation work | `LogicImmoAdapter` | `backend/tests/unit/test_logic_immo_adapter.py::test_logic_immo_parse_raw_ads`, `::test_logic_immo_fallback_generation` |
| `REQ-SCRAPE-006` | SeLoger parsing and fallback generation work | `SeLogerAdapter` | `backend/tests/unit/test_seloger_adapter.py::test_seloger_parse_raw_ads`, `::test_seloger_fallback_generation` |
| `REQ-SCRAPE-007` | Shared normalization helpers clean HTML/text/features | `normalization.py` | `backend/tests/unit/test_property.py::test_standardization_and_cleaning_helpers` |

## 4. Known Gaps

- `REQ-API-005/006/007` need explicit tests (detail 404, validation 422, export 404).
- `backend/tests/integration/` is empty; the vertical slice scan → Excel → API is not yet covered.
- Frontend has no test runner; `npm run build` is the only gate.

Add a row here **before** implementing a new rule — the matrix is the contract, the test is the proof.
