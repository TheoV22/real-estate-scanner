# TAD Traceability Matrix

> Every domain invariant, architectural constraint, and API requirement maps to at least one
> enforcing test. IDs are stable; do not renumber. Update the test path when a test moves.

**Baseline**: 93 tests passing · total coverage 88% · core ≈94% · ports 100%.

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
| `INV-017` | Listings outside requested postal codes are discarded before valuation/persistence; source failures are logged and skipped without mock data | `ScanFilter.matches_postal_code`, `ScanListingsUseCase.execute` | `backend/tests/unit/test_scanner.py::test_scan_discards_listings_outside_requested_postal_codes`, `::test_scan_logs_and_keeps_partial_results_when_a_source_fails`, `::test_scan_returns_empty_result_when_all_sources_fail` |
| `INV-018` | Complete raw portal payloads are persisted before mapping; unmappable rows remain stored | `RawListing`, `JsonlRawListingRepository`, `ScanListingsUseCase._fetch_all_sources` | `backend/tests/unit/test_raw_listing_repository.py::test_jsonl_raw_repository_round_trips_complete_payload`, `::test_jsonl_raw_repository_keeps_latest_record_per_listing`, `::test_jsonl_raw_repository_filters_by_source_and_ignores_corrupt_lines`, `backend/tests/unit/test_scanner.py::test_scan_persists_raw_listings_even_when_normalization_fails` |
| `INV-019` | The use case applies the authoritative filter (postal code, price, surface, type) after mapping; adapters only pre-filter | `ScanFilter.matches_listing` | `backend/tests/unit/test_scanner.py::test_scan_discards_listings_outside_requested_postal_codes`, `backend/tests/unit/test_api.py::test_scan_response_excludes_out_of_scope_postal_codes`, `backend/tests/unit/test_scanner.py::test_scan_filter_matches_listing_applies_price_surface_type_and_postal_scope` |
| `INV-020` | API responses expose exactly the 19 frontend-contract top-level fields (original 18 + nested `investment`); raw/domain-only fields never leak verbatim | `PropertyResponseSchema`, `InvestmentResponseSchema` | `backend/tests/unit/test_api.py::test_property_response_matches_frontend_contract` |
| `INV-021` | `InvestmentProfile` serializes JSON-safely, deserializes tolerantly, and rejects non-positive price history entries | `InvestmentProfile`, `PriceHistoryEntry` | `backend/tests/unit/test_investment.py::test_investment_profile_round_trips_json_safe_and_tolerates_corrupt_fields`, `::test_price_history_entry_rejects_non_positive_price` |
| `INV-022` | Detail enrichment skips fresh entries, caps attempts per source, sleeps between actual detail requests, and counts failures/missing raw payloads toward the cap | `EnrichListingsUseCase` | `backend/tests/unit/test_enrich_listings.py::test_enrich_skips_fresh_and_out_of_scope_and_persists_detail`, `::test_enrich_caps_batch_and_sleeps_between_actual_detail_requests`, `::test_enrich_counts_failures_and_missing_raw_then_continues` |
| `INV-023` | Blocked detail source stops that source for the run while keeping already-persisted enrichment | `EnrichListingsUseCase.execute` | `backend/tests/unit/test_enrich_listings.py::test_enrich_stops_source_on_portal_blocked_and_keeps_prior_results` |
| `INV-024` | Structured detail payloads are stored separately from summary payloads and preserved across later summary refresh; ParuVendu detail payload is structured JSON, not HTML | `RawListing`, `JsonlRawListingRepository`, `ParuVenduAdapter` | `backend/tests/unit/test_raw_listing_repository.py::test_jsonl_raw_repository_round_trips_detail_and_preserves_it_on_summary_refresh`, `backend/tests/unit/test_paruvendu_adapter.py::test_paruvendu_parse_detail_html_extracts_structured_investment_data` |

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
| `REQ-API-009` | Scan responses exclude listings outside the requested postal codes | `POST /api/scan` | `backend/tests/unit/test_api.py::test_scan_response_excludes_out_of_scope_postal_codes` |
| `REQ-API-010` | Property responses include an always-present nested `investment` block with default empty profile plus mapped summary/detail data | `GET /api/properties`, `PropertyResponseSchema`, `InvestmentResponseSchema` | `backend/tests/unit/test_api.py::test_property_response_matches_frontend_contract` |

## 3. Persistence & Scraping

| ID | Requirement | Component | Enforcing Test |
| :--- | :--- | :--- | :--- |
| `REQ-STORE-001` | Save then retrieve preserves entities and valuation | `ExcelPropertyRepository` | `backend/tests/unit/test_excel_repository.py::test_excel_repository_save_and_retrieve` |
| `REQ-STORE-002` | Persisting/updating an entity round-trips `InvestmentProfile` JSON and matches existing rows by `external_id` | `ExcelPropertyRepository` | `backend/tests/unit/test_excel_repository.py::test_excel_repository_persists_investment_and_updates_existing_row` |
| `REQ-SCRAPE-001` | Bien'ici raw payloads normalize into domain entities | `BienIciAdapter` | `backend/tests/unit/test_bienici_adapter.py::test_bienici_parse_raw_ads_maps_domain_fields`, `::test_bienici_parse_skips_ads_without_price_or_surface` |
| `REQ-SCRAPE-002` | Bien'ici resolves a city zone id, uses `zoneIdsByTypes` filters, prefers postal codes, and never fabricates listings | `BienIciAdapter` | `backend/tests/unit/test_bienici_adapter.py::test_bienici_select_zone_ids_prefers_city_type_for_postal_code`, `::test_bienici_request_params_use_zone_ids_and_filters`, `::test_bienici_fetch_listings_scopes_postal_code_and_skips_programmes`, `::test_bienici_empty_payload_returns_no_listings` |
| `REQ-SCRAPE-003` | Bien'ici serialization/ML features are preserved | `BienIciAdapter` | `backend/tests/unit/test_bienici_adapter.py::test_bienici_ml_features_and_serialization` |
| `REQ-SCRAPE-004` | ParuVendu list cards normalize into domain entities and reject out-of-department cards or missing fields | `ParuVenduAdapter` | `backend/tests/unit/test_paruvendu_adapter.py::test_paruvendu_parse_listing_page_maps_card_fields`, `::test_paruvendu_parse_listing_page_handles_private_house_and_absolute_url`, `::test_paruvendu_skips_cards_with_missing_or_invalid_fields`, `::test_paruvendu_skips_cards_from_another_department` |
| `REQ-SCRAPE-005` | ParuVendu queries use the exact `lo` postal code, respect limits/filters, and require a postal code | `ParuVenduAdapter` | `backend/tests/unit/test_paruvendu_adapter.py::test_paruvendu_fetch_uses_exact_postal_code_and_respects_limit`, `::test_paruvendu_fetch_without_postal_code_returns_no_listings` |
| `REQ-SCRAPE-006` | Notaires resolves localite ids, maps APP/MAI/IMM rows, skips missing surface/viager/unsupported rows, and paginates the sale search | `NotairesAdapter` | `backend/tests/unit/test_notaires_adapter.py::test_notaires_parse_rows_maps_appartement_and_extracts_rooms_from_description`, `::test_notaires_parse_rows_maps_house_and_building`, `::test_notaires_parse_rows_skips_missing_surface_and_unsupported_types`, `::test_notaires_select_localite_ids_matches_postal_code_only`, `::test_notaires_fetch_uses_localite_search_and_filters_rows`, `::test_notaires_fetch_returns_no_listings_when_postal_code_not_found` |
| `REQ-SCRAPE-007` | All live scrapers raise `ScrapingError` on transport failures and non-200 responses instead of falling back | `BienIciAdapter`, `ParuVenduAdapter`, `NotairesAdapter` | `backend/tests/unit/test_scraper_failures.py::test_adapter_raises_scraping_error_on_transport_failure`, `::test_adapter_raises_scraping_error_on_non_200` |
| `REQ-SCRAPE-008` | Shared normalization helpers clean HTML/text/features | `normalization.py` | `backend/tests/unit/test_property.py::test_standardization_and_cleaning_helpers` |
| `REQ-SCRAPE-009` | Each adapter preserves its full portal payload in `RawListing` before mapping and exposes a separate mapper | `BienIciAdapter`, `ParuVenduAdapter`, `NotairesAdapter` | `backend/tests/unit/test_bienici_adapter.py::test_bienici_fetch_raw_listings_preserves_complete_ad`, `::test_bienici_map_raw_listing_preserves_complete_ad_payload`, `backend/tests/unit/test_paruvendu_adapter.py::test_paruvendu_parse_raw_listing_page_preserves_every_card_field`, `::test_paruvendu_map_raw_listing_builds_entity_from_payload`, `backend/tests/unit/test_notaires_adapter.py::test_notaires_fetch_raw_listings_preserves_rows_and_search_metadata`, `::test_notaires_map_raw_listing_preserves_complete_row_payload` |
| `REQ-SCRAPE-010` | Detail adapters fetch one detail resource and merge structured investment/entity fields: Bien'ici ad JSON, Notaires annonce JSON, ParuVendu structured extraction (no HTML) | `BienIciAdapter`, `NotairesAdapter`, `ParuVenduAdapter` | `backend/tests/unit/test_bienici_adapter.py::test_bienici_fetch_detail_requests_ad_json_and_attaches_payload`, `::test_bienici_apply_detail_merges_investment_profile_and_mirrored_fields`, `backend/tests/unit/test_notaires_adapter.py::test_notaires_fetch_detail_requests_annonce_endpoint`, `::test_notaires_apply_detail_merges_price_history_energy_copro_and_contact`, `backend/tests/unit/test_paruvendu_adapter.py::test_paruvendu_parse_detail_html_extracts_structured_investment_data`, `::test_paruvendu_apply_detail_merges_investment_into_entity` |
| `REQ-SCRAPE-011` | ParuVendu detail fetch raises `PortalBlockedError` on captcha/blocked response | `ParuVenduAdapter.fetch_detail` | `backend/tests/unit/test_paruvendu_adapter.py::test_paruvendu_fetch_detail_raises_portal_blocked_on_captcha` |
| `REQ-ENRICH-001` | Enrichment persists raw detail before updating Excel and skips fresh/out-of-scope properties | `EnrichListingsUseCase`, `ListingDetailSourcePort` | `backend/tests/unit/test_enrich_listings.py::test_enrich_skips_fresh_and_out_of_scope_and_persists_detail` |
| `REQ-ENRICH-002` | Enrichment caps per-source batch and sleeps between actual requests | `EnrichListingsUseCase` | `backend/tests/unit/test_enrich_listings.py::test_enrich_caps_batch_and_sleeps_between_actual_detail_requests` |
| `REQ-ENRICH-003` | Missing raw payloads and scraping failures are logged/counted toward cap and do not stop other listings | `EnrichListingsUseCase` | `backend/tests/unit/test_enrich_listings.py::test_enrich_counts_failures_and_missing_raw_then_continues` |
| `REQ-ENRICH-004` | CLI `make enrich` wires all adapters, Excel store, JSONL raw store, Lille defaults, and configurable batch/TTL | `scripts/enrich.py`, `EnrichListingsUseCase` | `backend/tests/unit/test_enrich_cli.py::test_enrich_cli_wires_empty_store_and_reports_zero_counts` |

## 4. Known Gaps

- `REQ-API-005/006/007` need explicit tests (detail 404, validation 422, export 404).
- `backend/tests/integration/` is empty; the vertical slice scan → Excel → API is not yet covered.
- Frontend has no test runner; `npm run build` is the only gate.

Add a row here **before** implementing a new rule — the matrix is the contract, the test is the proof.
