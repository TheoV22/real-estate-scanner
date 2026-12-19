"""BienICI real estate portal scraper adapter implementing ListingSourcePort."""

import json
from dataclasses import replace
from datetime import datetime
from typing import Any

import httpx

from backend.src.adapters.scrapers.normalization import (
    clean_html_text,
    detect_investment_keywords,
    detect_renovation_potential,
    extract_coprop_details,
    extract_department,
    extract_district,
    extract_features,
    extract_proximity,
    first_postal_code,
    is_blocked_response,
    merge_profile_into_entity,
    merge_profiles,
    safe_bool,
    safe_float,
    safe_int,
    standardize_postal_code,
)
from backend.src.core.entities.investment import InvestmentProfile
from backend.src.core.entities.property import PropertyEntity
from backend.src.core.entities.raw_listing import RawListing
from backend.src.core.entities.value_objects import (
    BuildingCondition,
    ContactType,
    Coordinates,
    EnergyGrade,
    GHGGrade,
    HeatingType,
    Price,
    PropertyType,
    SurfaceArea,
)
from backend.src.core.errors import DomainError, PortalBlockedError, ScrapingError
from backend.src.core.use_cases.scan_listings import ScanFilter

BIENICI_SEARCH_URL = "https://www.bienici.com/realEstateAds.json"
BIENICI_DETAIL_URL = "https://www.bienici.com/realEstateAd.json"
BIENICI_SUGGEST_URL = "https://res.bienici.com/suggest.json"
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
}
MAX_PAGE_SIZE = 100
SUPPORTED_PROPERTY_TYPES = frozenset({"flat", "house", "building"})
SUPPORTED_AD_TYPES = frozenset({"buy", "prestige"})
PROPERTY_TYPE_TO_BIENICI = {
    PropertyType.APARTMENT: "flat",
    PropertyType.HOUSE: "house",
    PropertyType.BUILDING: "building",
}


class BienIciAdapter:
    """Scraper adapter for Bien'ici French real estate portal."""

    source_name = "bienici"
    detail_delay_seconds = 0.5

    def __init__(self, timeout: float = 15.0) -> None:
        self._timeout = timeout

    async def fetch_raw_listings(self, scan_filter: ScanFilter) -> list[RawListing]:
        """Fetch complete Bien'ici ads, preserving every field returned by the API."""
        criteria = scan_filter if isinstance(scan_filter, ScanFilter) else ScanFilter()
        try:
            async with httpx.AsyncClient(headers=DEFAULT_HEADERS, timeout=self._timeout) as client:
                zone_ids = await self._resolve_zone_ids(client, criteria)
                if not zone_ids:
                    return []
                raw_ads = await self._fetch_ads(client, criteria, zone_ids)
        except ScrapingError:
            raise
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise ScrapingError(f"Bien'ici fetch failed: {exc}") from exc
        return [
            RawListing(
                source="bienici",
                external_id=str(ad.get("id", "")),
                url=f"https://www.bienici.com/annonce/{ad.get('id', '')}",
                payload=ad,
            )
            for ad in raw_ads
            if ad.get("id")
        ]

    async def fetch_listings(self, scan_filter: ScanFilter) -> list[PropertyEntity]:
        """Fetch and normalize live Bien'ici ads, never fabricating listings."""
        raw_listings = await self.fetch_raw_listings(scan_filter)
        return [entity for raw in raw_listings if (entity := self.map_raw_listing(raw)) is not None]

    def map_raw_listing(self, raw: RawListing) -> PropertyEntity | None:
        """Normalize one stored Bien'ici ad into a domain entity."""
        if raw.source != "bienici":
            return None
        return self._map_single_ad(raw.payload)

    async def fetch_detail(self, raw: RawListing) -> RawListing:
        """Fetch the complete Bien'ici ad JSON for one summary listing."""
        if raw.source != "bienici":
            raise ScrapingError(f"Bien'ici adapter cannot enrich source {raw.source}")
        try:
            async with httpx.AsyncClient(headers=DEFAULT_HEADERS, timeout=self._timeout) as client:
                response = await client.get(BIENICI_DETAIL_URL, params={"id": raw.external_id})
        except httpx.HTTPError as exc:
            raise ScrapingError(f"Bien'ici detail fetch failed: {exc}") from exc
        if is_blocked_response(response.status_code, response.text):
            raise PortalBlockedError(
                f"Bien'ici detail blocked (HTTP {response.status_code}) for {raw.external_id}"
            )
        if response.status_code != 200:
            raise ScrapingError(
                f"Bien'ici detail returned HTTP {response.status_code} for {raw.external_id}"
            )
        try:
            payload = response.json()
        except ValueError as exc:
            raise ScrapingError(f"Bien'ici detail returned invalid JSON: {exc}") from exc
        if not isinstance(payload, dict):
            raise ScrapingError("Bien'ici detail returned an unexpected payload shape")
        return raw.with_detail(payload)

    def apply_detail(self, raw: RawListing, entity: PropertyEntity) -> PropertyEntity:
        """Merge detail-page ad fields and contact relative data into the entity."""
        if raw.source != "bienici" or not isinstance(raw.detail_payload, dict):
            return entity
        ad = raw.detail_payload
        detail_url = f"https://www.bienici.com/annonce/{raw.external_id}"
        profile = self._build_investment_profile(
            ad,
            detail_fetched_at=raw.detail_fetched_at,
            detail_url=detail_url,
        )
        merged_profile = merge_profiles(entity.investment, profile)
        description = clean_html_text(str(ad.get("description") or ""))
        images = self._extract_images(ad)
        has_reno = detect_renovation_potential(f"{ad.get('title', '')} {description}") or bool(
            merged_profile.work_to_do
        )
        features = extract_features(
            description=description,
            has_elevator=merged_profile.has_elevator,
            has_balcony=merged_profile.has_balcony,
            has_terrace=merged_profile.has_terrace,
            has_garden=merged_profile.has_garden,
            has_parking=merged_profile.has_parking,
            has_cellar=merged_profile.has_cellar,
            has_renovation=has_reno,
            is_furnished=merged_profile.is_furnished,
        )
        enriched = merge_profile_into_entity(
            entity,
            merged_profile,
            description=description or None,
            images=images or None,
            features=features,
        )
        return replace(enriched, has_renovation_potential=True) if has_reno else enriched

    async def _resolve_zone_ids(self, client: httpx.AsyncClient, criteria: ScanFilter) -> list[str]:
        query = first_postal_code(criteria.postal_codes) or criteria.city
        if not query:
            return []
        response = await client.get(BIENICI_SUGGEST_URL, params={"q": query})
        if response.status_code != 200:
            raise ScrapingError(f"Bien'ici location lookup returned HTTP {response.status_code}")
        items = response.json()
        if not isinstance(items, list):
            raise ScrapingError("Bien'ici location lookup returned an unexpected payload")
        return self._select_zone_ids(items, criteria)

    @staticmethod
    def _select_zone_ids(items: list[Any], criteria: ScanFilter) -> list[str]:
        postal_code = first_postal_code(criteria.postal_codes)
        if postal_code:
            for item in items:
                if not isinstance(item, dict):
                    continue
                if item.get("type") == "city" and postal_code in (item.get("postalCodes") or []):
                    zone_ids = item.get("zoneIds") or []
                    if zone_ids:
                        return [str(zone) for zone in zone_ids]
            for item in items:
                if not isinstance(item, dict):
                    continue
                if postal_code in (item.get("postalCodes") or []):
                    zone_ids = item.get("zoneIds") or []
                    if zone_ids:
                        return [str(zone) for zone in zone_ids]
            return []

        wanted = (criteria.city or "").strip().lower()
        for item in items:
            if not isinstance(item, dict):
                continue
            if str(item.get("name") or "").strip().lower() == wanted and item.get("zoneIds"):
                return [str(zone) for zone in item["zoneIds"]]
        for item in items:
            if isinstance(item, dict) and item.get("type") == "city" and item.get("zoneIds"):
                return [str(zone) for zone in item["zoneIds"]]
        return []

    async def _fetch_ads(
        self, client: httpx.AsyncClient, criteria: ScanFilter, zone_ids: list[str]
    ) -> list[dict[str, Any]]:
        page_size = max(1, min(criteria.limit, MAX_PAGE_SIZE))
        collected: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        offset = 0
        while len(collected) < criteria.limit:
            params = self._build_request_params(criteria, zone_ids, size=page_size, offset=offset)
            response = await client.get(BIENICI_SEARCH_URL, params=params)
            if response.status_code != 200:
                raise ScrapingError(f"Bien'ici returned HTTP {response.status_code}")
            data = response.json()
            if not isinstance(data, dict):
                raise ScrapingError("Bien'ici returned an unexpected payload shape")
            raw_ads = data.get("realEstateAds", [])
            if not isinstance(raw_ads, list):
                raise ScrapingError("Bien'ici returned a non-list ads payload")
            if not raw_ads:
                break
            for ad in raw_ads:
                if not isinstance(ad, dict):
                    continue
                ad_id = str(ad.get("id") or "")
                if not ad_id or ad_id in seen_ids or not self._is_supported_ad(ad):
                    continue
                if not criteria.matches_postal_code(ad.get("postalCode")):
                    continue
                seen_ids.add(ad_id)
                collected.append(ad)
                if len(collected) >= criteria.limit:
                    break
            total = safe_int(data.get("total")) or 0
            offset += page_size
            if offset >= total:
                break
        return collected

    def _build_request_params(
        self,
        criteria: ScanFilter,
        zone_ids: list[str],
        *,
        size: int,
        offset: int,
    ) -> dict[str, str]:
        filters: dict[str, Any] = {
            "size": size,
            "from": offset,
            "filterType": "buy",
            "propertyType": self._resolve_property_types(criteria),
            "page": 1,
            "sortBy": "publicationDate",
            "sortOrder": "desc",
            "onTheMarket": [True],
            "zoneIdsByTypes": {"zoneIds": zone_ids},
        }
        if criteria.max_price:
            filters["maxPrice"] = int(criteria.max_price)
        if criteria.min_price:
            filters["minPrice"] = int(criteria.min_price)
        if criteria.min_surface:
            filters["minArea"] = int(criteria.min_surface)
        return {
            "filters": json.dumps(filters, separators=(",", ":")),
            "extensionType": "extendedIfNoResult",
        }

    @staticmethod
    def _resolve_property_types(criteria: ScanFilter) -> list[str]:
        if criteria.property_type:
            mapped = PROPERTY_TYPE_TO_BIENICI.get(PropertyType.from_string(criteria.property_type))
            if mapped:
                return [mapped]
        return sorted(SUPPORTED_PROPERTY_TYPES)

    @staticmethod
    def _is_supported_ad(ad: dict[str, Any]) -> bool:
        return (
            ad.get("propertyType") in SUPPORTED_PROPERTY_TYPES
            and ad.get("adType") in SUPPORTED_AD_TYPES
        )

    def parse_ads(self, raw_ads: list[dict[str, Any]]) -> list[PropertyEntity]:
        properties: list[PropertyEntity] = []
        for ad in raw_ads:
            prop = self._map_single_ad(ad)
            if prop:
                properties.append(prop)
        return properties

    def _map_single_ad(self, ad: dict[str, Any]) -> PropertyEntity | None:
        try:
            ext_id = str(ad.get("id", ""))
            price_val = safe_float(ad.get("price")) or 0.0
            surface_val = safe_float(ad.get("surfaceArea")) or 0.0
            if not ext_id or price_val <= 0 or surface_val <= 0:
                return None
            return self._build_entity_from_ad(ad, ext_id, price_val, surface_val)
        except (ValueError, TypeError, KeyError, DomainError):
            return None

    def _build_entity_from_ad(
        self, ad: dict[str, Any], ext_id: str, price_val: float, surface_val: float
    ) -> PropertyEntity:
        loc = self._extract_location(ad)
        desc = clean_html_text(str(ad.get("description", "")))
        prop_type = PropertyType.from_string(ad.get("propertyType"))
        title = str(ad.get("title") or f"{prop_type.value.title()} à {loc['city']}")
        has_reno = detect_renovation_potential(f"{title} {desc}")
        features, amen = self._extract_amenities(ad, desc, has_reno)
        coprop = self._extract_coprop(ad, f"{title} {desc}")
        invest = self._extract_investment_signals(ad, f"{title} {desc}", prop_type, has_reno)
        contact = self._resolve_contact_type(ad)
        fin = self._extract_financials(ad, contact)
        layout = self._extract_layout(ad)
        energy = self._extract_energy(ad)
        profile = self._build_investment_profile(
            ad,
            description=desc,
            location=loc,
            detail_fetched_at=None,
            detail_url=None,
        )
        attrs = {
            **loc,
            **fin,
            **layout,
            **amen,
            **coprop,
            **energy,
            **invest,
            "features": features,
            "images": self._extract_images(ad),
            "extra_attributes": {"reference": ad.get("reference"), "id": ext_id},
            "investment": profile,
            "published_at": self._parse_published_date(ad),
            "construction_year": safe_int(ad.get("yearOfConstruction")),
            "building_condition": self._resolve_condition(ad),
            "raw_property_type": str(ad.get("propertyType", "")),
        }
        return PropertyEntity(
            id=f"bienici-{ext_id}",
            source="bienici",
            external_id=ext_id,
            title=title,
            property_type=prop_type,
            price=Price(price_val),
            surface=SurfaceArea(surface_val),
            contact_type=contact,
            description=desc,
            url=f"https://www.bienici.com/annonce/{ext_id}",
            **attrs,
        )

    @staticmethod
    def _extract_location(ad: dict[str, Any]) -> dict[str, Any]:
        postal_code = standardize_postal_code(ad.get("postalCode"))
        district_data = ad.get("district")
        district = extract_district(postal_code)
        if isinstance(district_data, dict):
            neighborhood = district_data.get("name") or district_data.get("libelle")
            insee = district_data.get("code_insee") or district_data.get("insee_code")
        else:
            neighborhood = ad.get("neighborhood")
            insee = None
        return {
            "city": str(ad.get("city") or "France"),
            "postal_code": postal_code,
            "department": ad.get("departmentCode") or extract_department(postal_code),
            "district": district,
            "insee_code": str(insee) if insee else None,
            "neighborhood": str(neighborhood) if neighborhood else None,
            "region": ad.get("region"),
            "coordinates": BienIciAdapter._extract_coords(ad),
            "is_address_exact": bool(ad.get("addressKnown", False)),
        }

    @staticmethod
    def _extract_layout(ad: dict[str, Any]) -> dict[str, Any]:
        return {
            "rooms": safe_int(ad.get("roomsQuantity")),
            "bedrooms": safe_int(ad.get("bedroomsQuantity")),
            "bathrooms": safe_int(ad.get("bathroomsQuantity")),
            "toilets": safe_int(ad.get("toiletQuantity")),
            "floor": safe_int(ad.get("floor")),
            "total_floors": safe_int(ad.get("floorQuantity")),
            "exposure": ad.get("exposure"),
        }

    @staticmethod
    def _extract_amenities(
        ad: dict[str, Any], desc: str, has_reno: bool
    ) -> tuple[list[str], dict[str, Any]]:
        has_elev = ad.get("hasElevator")
        has_balc = ad.get("hasBalcony")
        has_terr = ad.get("hasTerrace")
        has_gard = ad.get("hasGarden")
        has_cell = ad.get("hasCellar")
        is_furn = ad.get("isFurnished")
        park_qty = safe_int(ad.get("parkingPlacesQuantity"))
        has_park = bool(park_qty or ad.get("hasParking"))
        features = extract_features(
            description=desc,
            has_elevator=has_elev,
            has_balcony=has_balc,
            has_terrace=has_terr,
            has_garden=has_gard,
            has_parking=has_park,
            has_cellar=has_cell,
            has_renovation=has_reno,
            is_furnished=is_furn,
        )
        flags = {
            "has_elevator": has_elev,
            "has_balcony": has_balc,
            "has_terrace": has_terr,
            "has_garden": has_gard,
            "has_parking": has_park,
            "parking_places": park_qty,
            "has_cellar": has_cell,
            "is_furnished": is_furn,
        }
        return features, flags

    @staticmethod
    def _extract_coprop(ad: dict[str, Any], text: str) -> dict[str, Any]:
        # Detailed copropriété enrichment (fees, procedure, lots) is a follow-up change.
        text_coprop = extract_coprop_details(text)
        is_coprop = ad.get("isInCondominium")
        if is_coprop is None:
            is_coprop = text_coprop.get("is_coprop")
        return {
            "is_coprop": is_coprop,
            "coprop_lots_count": text_coprop.get("coprop_lots_count"),
            "coprop_annual_charges": text_coprop.get("coprop_annual_charges"),
            "coprop_has_procedure": text_coprop.get("coprop_has_procedure"),
        }

    @staticmethod
    def _extract_investment_signals(
        ad: dict[str, Any], text: str, prop_type: PropertyType, has_reno: bool
    ) -> dict[str, Any]:
        lower = text.lower()
        is_building = prop_type == PropertyType.BUILDING or "immeuble" in lower
        is_subdiv = any(word in lower for word in ("division", "divisible", "plateau"))
        return {
            "has_renovation_potential": has_reno,
            "is_entire_building": is_building,
            "is_subdividable": is_subdiv,
            "keywords_detected": detect_investment_keywords(text),
        }

    @staticmethod
    def _extract_financials(ad: dict[str, Any], contact_type: ContactType) -> dict[str, Any]:
        fees_charged_to = str(ad.get("feesChargedTo") or "").lower()
        fees_included: bool | None = None
        if fees_charged_to in {"purchaser", "acquereur", "acquéreur"}:
            fees_included = True
        elif fees_charged_to == "seller":
            fees_included = False
        elif contact_type == ContactType.PRIVATE:
            fees_included = False
        return {
            "charges_monthly": None,
            "charges_per_lot": None,
            "property_tax_annual": safe_float(ad.get("propertyTax")),
            "agency_fees_included": fees_included,
            "agency_fee_percentage": safe_float(ad.get("agencyFeePercentage")),
        }

    @staticmethod
    def _extract_energy(ad: dict[str, Any]) -> dict[str, Any]:
        return {
            "energy_grade": EnergyGrade.from_string(ad.get("energyClassification")),
            "energy_consumption": safe_float(ad.get("energyValue")),
            "ghg_grade": GHGGrade.from_string(ad.get("greenhouseGazClassification")),
            "ghg_emission": safe_float(ad.get("greenhouseGazValue")),
            "heating_type": HeatingType.from_string(ad.get("heating")),
        }

    @staticmethod
    def _extract_images(ad: dict[str, Any]) -> list[str]:
        raw_photos = ad.get("photos", ad.get("images", []))
        images: list[str] = []
        for photo in raw_photos:
            if isinstance(photo, dict):
                url = photo.get("url") or photo.get("url_photo")
                if url:
                    images.append(str(url))
            elif isinstance(photo, str) and photo:
                images.append(photo)
        return images

    @staticmethod
    def _parse_published_date(ad: dict[str, Any]) -> datetime | None:
        raw_date = ad.get("publicationDate") or ad.get("publishedAt") or ad.get("date")
        if not raw_date:
            return None
        try:
            return datetime.fromisoformat(str(raw_date).replace("Z", "+00:00"))
        except ValueError:
            return None

    @staticmethod
    def _resolve_condition(ad: dict[str, Any]) -> BuildingCondition:
        if ad.get("newProperty") is True or ad.get("isRecent") is True:
            return BuildingCondition.NEW
        return BuildingCondition.UNKNOWN

    @staticmethod
    def _resolve_contact_type(ad: dict[str, Any]) -> ContactType:
        account_type = str(ad.get("accountType") or "").strip().lower()
        if account_type in {"private", "particulier", "individual"}:
            return ContactType.PRIVATE
        if account_type in {"agency", "mandatary", "network", "developer"}:
            return ContactType.AGENCY
        if ad.get("adCreatedByPro") is False:
            return ContactType.PRIVATE
        if ad.get("adCreatedByPro") is True:
            return ContactType.AGENCY
        return ContactType.OTHER

    def _build_investment_profile(
        self,
        ad: dict[str, Any],
        *,
        description: str = "",
        location: dict[str, Any] | None = None,
        detail_fetched_at: datetime | None = None,
        detail_url: str | None = None,
    ) -> InvestmentProfile:
        loc = location or self._extract_location(ad)
        desc = description or clean_html_text(str(ad.get("description") or ""))
        text = f"{ad.get('title', '')} {desc}"
        coprop_text = extract_coprop_details(text)
        annual_fees = safe_float(ad.get("annualCondominiumFees"))
        is_coprop = safe_bool(ad.get("isInCondominium"))
        if is_coprop is None:
            is_coprop = coprop_text.get("is_coprop")
        lots = safe_int(ad.get("condominiumLotsQuantity"))
        if lots is None:
            lots = coprop_text.get("coprop_lots_count")
        procedure = safe_bool(ad.get("isCondominiumInProcedure"))
        if procedure is None:
            procedure = coprop_text.get("coprop_has_procedure")
        raw_contact = ad.get("contactRelativeData")
        contact_data = raw_contact if isinstance(raw_contact, dict) else {}
        contact = self._resolve_contact_type(ad)
        seller_type = {
            ContactType.PRIVATE: "private",
            ContactType.AGENCY: "agency",
        }.get(contact)
        if seller_type is None and contact_data:
            is_pro = safe_bool(contact_data.get("contactIsPro"))
            is_agency = safe_bool(contact_data.get("contactIsAgency"))
            if is_pro or is_agency:
                seller_type = "agency"
            elif is_pro is False or is_agency is False:
                seller_type = "private"
        address = contact_data.get("address")
        agency_city = address.get("city") if isinstance(address, dict) else None
        phone = contact_data.get("phoneToDisplay")
        has_phone = bool(str(phone).strip()) if phone else None
        if has_phone is None and "hasPhoneToDisplay" in contact_data:
            has_phone = safe_bool(contact_data.get("hasPhoneToDisplay"))
        parking_places = safe_int(ad.get("parkingPlacesQuantity"))
        garages = safe_int(ad.get("garagesQuantity"))
        has_garage = safe_bool(ad.get("hasGarage"))
        if has_garage is None and garages:
            has_garage = True
        has_parking = safe_bool(ad.get("hasParking"))
        if has_parking is None and (parking_places or garages):
            has_parking = True
        coords = self._extract_coords(ad)
        return InvestmentProfile(
            detail_fetched_at=detail_fetched_at,
            detail_url=detail_url,
            reference=self._str_or_none(ad.get("reference")),
            is_exclusive=safe_bool(ad.get("isExclusiveSaleMandate")),
            price_without_fees=safe_float(ad.get("priceWithoutFees")),
            agency_fee_percentage=safe_float(ad.get("agencyFeePercentage")),
            fees_charged_to=self._normalize_fees_charged_to(ad.get("feesChargedTo")),
            charges_monthly=round(annual_fees / 12, 2) if annual_fees is not None else None,
            coprop_annual_charges=annual_fees,
            property_tax_annual=safe_float(ad.get("propertyTax")),
            price_reduced=safe_bool(ad.get("priceHasDecreased")),
            is_coprop=is_coprop,
            coprop_lots_count=lots,
            coprop_has_procedure=procedure,
            coprop_procedure_details=self._str_or_none(ad.get("condominiumDetailedProcedure")),
            energy_grade=EnergyGrade.from_string(ad.get("energyClassification")),
            energy_consumption=safe_float(ad.get("energyValue")),
            ghg_grade=GHGGrade.from_string(ad.get("greenhouseGazClassification")),
            ghg_emission=safe_float(ad.get("greenhouseGazValue")),
            dpe_date=self._str_or_none(ad.get("energyPerformanceDiagnosticDate")),
            energy_cost_annual_min=safe_float(ad.get("minEnergyConsumption")),
            energy_cost_annual_max=safe_float(ad.get("maxEnergyConsumption")),
            energy_cost_reference_year=self._extract_energy_reference_year(ad),
            heating_type=HeatingType.from_string(ad.get("heating")),
            work_to_do=safe_bool(ad.get("workToDo")),
            carrez_surface=self._first_float(ad, "carrezSurface", "surfaceCarrez"),
            land_surface=safe_float(ad.get("landSurfaceArea")),
            rooms=safe_int(ad.get("roomsQuantity")),
            bedrooms=safe_int(ad.get("bedroomsQuantity")),
            bathrooms=safe_int(ad.get("bathroomsQuantity")),
            shower_rooms=safe_int(ad.get("showerRoomsQuantity")),
            toilets=safe_int(ad.get("toiletQuantity")),
            floor=safe_int(ad.get("floor")),
            total_floors=safe_int(ad.get("floorQuantity")),
            construction_year=safe_int(ad.get("yearOfConstruction")),
            building_condition=self._resolve_condition(ad),
            exposure=self._str_or_none(ad.get("exposure")),
            has_elevator=safe_bool(ad.get("hasElevator")),
            has_balcony=safe_bool(ad.get("hasBalcony")),
            balcony_surface=safe_float(ad.get("balconySurfaceArea")),
            has_terrace=safe_bool(ad.get("hasTerrace")),
            terrace_surface=safe_float(ad.get("terraceSurfaceArea")),
            has_garden=safe_bool(ad.get("hasGarden")),
            garden_surface=safe_float(ad.get("gardenSurfaceArea")),
            has_parking=has_parking,
            parking_places=parking_places,
            has_garage=has_garage,
            has_cellar=safe_bool(ad.get("hasCellar")),
            is_furnished=safe_bool(ad.get("isFurnished")),
            has_pool=safe_bool(ad.get("hasPool")),
            has_air_conditioning=safe_bool(ad.get("hasAirConditioning")),
            is_duplex=safe_bool(ad.get("isDuplex")),
            is_studio=safe_bool(ad.get("isStudio")),
            has_fiber=self._extract_fiber(ad),
            has_georisques_mention=safe_bool(ad.get("hasGeorisquesMention")),
            latitude=coords.latitude if coords else None,
            longitude=coords.longitude if coords else None,
            neighborhood=self._str_or_none(loc.get("neighborhood")),
            proximity=tuple(extract_proximity(text)),
            is_address_exact=safe_bool(ad.get("addressKnown")),
            agency_name=self._str_or_none(
                contact_data.get("agencyNameToDisplay")
                or contact_data.get("contactNameToDisplay")
                or ad.get("accountDisplayName")
            ),
            agency_city=self._str_or_none(agency_city),
            seller_type=seller_type,
            has_contact_email=safe_bool(contact_data.get("hasEmailToDisplay"))
            if contact_data
            else None,
            has_contact_phone=has_phone,
        )

    @staticmethod
    def _str_or_none(value: Any) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    @staticmethod
    def _first_float(data: dict[str, Any], *keys: str) -> float | None:
        for key in keys:
            value = data.get(key)
            if value is not None:
                parsed = safe_float(value)
                if parsed is not None:
                    return parsed
        return None

    @staticmethod
    def _normalize_fees_charged_to(value: Any) -> str | None:
        text = str(value or "").strip().lower()
        if text in {"purchaser", "acquereur", "acquéreur", "buyer"}:
            return "purchaser"
        if text in {"seller", "vendeur"}:
            return "seller"
        return text or None

    @staticmethod
    def _extract_energy_reference_year(ad: dict[str, Any]) -> int | None:
        raw = ad.get("energySimulationReferenceDate") or ad.get("energyPerformanceDiagnosticDate")
        if raw is None:
            return None
        text = str(raw).strip()
        if len(text) >= 4 and text[:4].isdigit():
            return int(text[:4])
        return safe_int(raw)

    @staticmethod
    def _extract_fiber(ad: dict[str, Any]) -> bool | None:
        status = str(ad.get("opticalFiberStatus") or "").strip().lower()
        if not status:
            return None
        if status.startswith("non") or status in {"indisponible", "absent", "no"}:
            return False
        if status in {"deploye", "déployé", "deployed", "raccordable", "eligible", "éligible"}:
            return True
        return None

    @staticmethod
    def _extract_coords(ad: dict[str, Any]) -> Coordinates | None:
        blur_info = ad.get("blurInfo")
        position = blur_info.get("position") if isinstance(blur_info, dict) else None
        if not isinstance(position, dict):
            return None
        lat = safe_float(position.get("lat"))
        lng = safe_float(position.get("lon") or position.get("lng"))
        if lat is None or lng is None:
            return None
        try:
            return Coordinates(latitude=lat, longitude=lng)
        except DomainError:
            return None
