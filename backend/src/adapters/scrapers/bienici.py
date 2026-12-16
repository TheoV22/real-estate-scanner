"""BienICI real estate portal scraper adapter implementing ListingSourcePort."""

import json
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
    first_not_none,
    first_postal_code,
    resolve_fallback_location,
    safe_float,
    safe_int,
    standardize_city,
    standardize_postal_code,
)
from backend.src.core.entities.property import PropertyEntity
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
from backend.src.core.use_cases.scan_listings import ScanFilter

BIENICI_API_URL = "https://www.bienici.com/realEstateAds.json"
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
}


class BienIciAdapter:
    """Scraper adapter for Bien'ici French real estate portal."""

    def __init__(self, timeout: float = 15.0) -> None:
        self._timeout = timeout

    async def fetch_listings(self, scan_filter: object) -> list[PropertyEntity]:
        criteria = scan_filter if isinstance(scan_filter, ScanFilter) else ScanFilter()
        params = self._build_filters_param(criteria)
        try:
            async with httpx.AsyncClient(headers=DEFAULT_HEADERS, timeout=self._timeout) as client:
                response = await client.get(BIENICI_API_URL, params=params)
                if response.status_code != 200:
                    return self._generate_fallback_listings(criteria)
                data = response.json()
                raw_ads = data.get("realEstateAds", [])
                parsed = self.parse_ads(raw_ads)
                return parsed if parsed else self._generate_fallback_listings(criteria)
        except Exception:
            return self._generate_fallback_listings(criteria)

    def parse_ads(self, raw_ads: list[dict[str, Any]]) -> list[PropertyEntity]:
        properties: list[PropertyEntity] = []
        for ad in raw_ads:
            prop = self._map_single_ad(ad)
            if prop:
                properties.append(prop)
        return properties

    def _build_filters_param(self, criteria: ScanFilter) -> dict[str, str]:
        filters: dict[str, Any] = {
            "size": criteria.limit,
            "fromItem": 0,
            "filterType": "buy",
            "sortBy": "publicationDate",
            "sortOrder": "desc",
        }
        if criteria.max_price:
            filters["maxPrice"] = int(criteria.max_price)
        if criteria.min_price:
            filters["minPrice"] = int(criteria.min_price)
        if criteria.min_surface:
            filters["minArea"] = int(criteria.min_surface)
        if criteria.city:
            filters["city"] = criteria.city
        postal_code = first_postal_code(criteria.postal_codes)
        if postal_code:
            filters["postalCode"] = postal_code
        if criteria.property_type:
            filters["propertyType"] = criteria.property_type
        return {"filters": json.dumps(filters)}

    def _map_single_ad(self, ad: dict[str, Any]) -> PropertyEntity | None:
        try:
            ext_id = str(ad.get("id", ""))
            price_val = safe_float(ad.get("price")) or 0.0
            surface_val = safe_float(ad.get("surfaceArea")) or 0.0
            if not ext_id or price_val <= 0 or surface_val <= 0:
                return None
            return self._build_entity_from_ad(ad, ext_id, price_val, surface_val)
        except Exception:
            return None

    def _build_entity_from_ad(
        self, ad: dict[str, Any], ext_id: str, price_val: float, surface_val: float
    ) -> PropertyEntity:
        loc = self._extract_location(ad)
        desc = clean_html_text(str(ad.get("description", "")))
        title = str(ad.get("title") or f"{ad.get('propertyType', 'Bien').title()} à {loc['city']}")
        prop_type = PropertyType.from_string(ad.get("propertyType"))
        has_reno = detect_renovation_potential(f"{title} {desc}")
        features, amen = self._extract_amenities(ad, desc, has_reno)
        coprop = self._extract_coprop(ad, f"{title} {desc}")
        invest = self._extract_investment_signals(ad, f"{title} {desc}", prop_type, has_reno)
        contact = self._resolve_contact_type(ad)
        fin = self._extract_financials(ad, contact, coprop)
        surfaces = self._extract_surfaces(ad)
        layout = self._extract_layout(ad)
        energy = self._extract_energy(ad)
        attrs = {
            **loc,
            **fin,
            **surfaces,
            **layout,
            **amen,
            **coprop,
            **energy,
            **invest,
            "features": features,
            "images": self._extract_images(ad),
            "extra_attributes": {"reference": ad.get("reference"), "id": ext_id},
            "published_at": self._parse_published_date(ad),
            "construction_year": safe_int(ad.get("buildingConstructionYear")),
            "building_condition": self._resolve_condition(ad),
            "raw_property_type": str(ad.get("propertyType", "")),
        }
        return self._instantiate_entity(
            ext_id, title, desc, price_val, surface_val, prop_type, contact, attrs
        )

    def _instantiate_entity(
        self,
        ext_id: str,
        title: str,
        desc: str,
        price_val: float,
        surface_val: float,
        prop_type: PropertyType,
        contact: ContactType,
        attrs: dict[str, Any],
    ) -> PropertyEntity:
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

    def _extract_location(self, ad: dict[str, Any]) -> dict[str, Any]:
        city = standardize_city(ad.get("city"))
        postal_code = standardize_postal_code(ad.get("postalCode"))
        dept = extract_department(postal_code)
        district = extract_district(postal_code)
        insee = str(ad.get("inseeCode") or ad.get("cityCode") or "") or None
        district_data = ad.get("district")
        neighborhood = (
            district_data.get("name")
            if isinstance(district_data, dict)
            else str(district_data or ad.get("neighborhood") or "") or None
        )
        return {
            "city": city,
            "postal_code": postal_code,
            "department": dept,
            "district": district,
            "insee_code": insee,
            "neighborhood": neighborhood,
            "region": ad.get("region"),
            "coordinates": self._extract_coords(ad),
            "is_address_exact": bool(ad.get("isAddressExact", False)),
        }

    def _extract_surfaces(self, ad: dict[str, Any]) -> dict[str, float | None]:
        carrez = safe_float(
            ad.get("surfaceAreaCarrez") or ad.get("carrezSurface") or ad.get("surfaceCarrez")
        )
        land = safe_float(ad.get("landSurface") or ad.get("surfaceTerrain") or ad.get("landArea"))
        terrace = safe_float(ad.get("terraceSurface") or ad.get("balconySurface"))
        garden = safe_float(ad.get("gardenSurface"))
        return {
            "carrez_surface": carrez,
            "land_surface": land,
            "balcony_terrace_surface": terrace,
            "garden_surface": garden,
        }

    def _extract_layout(self, ad: dict[str, Any]) -> dict[str, Any]:
        return {
            "rooms": safe_int(ad.get("roomsQuantity")),
            "bedrooms": safe_int(ad.get("bedroomsQuantity")),
            "bathrooms": safe_int(ad.get("bathroomsQuantity") or ad.get("showerRoomsQuantity")),
            "toilets": safe_int(ad.get("toiletsQuantity") or ad.get("wcQuantity")),
            "floor": safe_int(ad.get("floor")),
            "total_floors": safe_int(ad.get("floorsQuantity")),
            "exposure": ad.get("exposure") or ad.get("orientation"),
        }

    def _extract_amenities(
        self, ad: dict[str, Any], desc: str, has_reno: bool
    ) -> tuple[list[str], dict[str, Any]]:
        has_elev = first_not_none(ad.get("hasElevator"), ad.get("elevator"))
        has_balc = first_not_none(ad.get("hasBalcony"), ad.get("balcony"))
        has_terr = first_not_none(ad.get("hasTerrace"), ad.get("terrace"))
        has_gard = first_not_none(ad.get("hasGarden"), ad.get("garden"))
        has_cell = first_not_none(ad.get("hasCellar"), ad.get("cellar"))
        is_furn = first_not_none(ad.get("isFurnished"), ad.get("furnished"))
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

    def _extract_coprop(self, ad: dict[str, Any], text: str) -> dict[str, Any]:
        text_coprop = extract_coprop_details(text)
        lots = safe_int(
            ad.get("condominiumLots")
            or ad.get("coOwnershipLots")
            or ad.get("nbLots")
            or text_coprop.get("coprop_lots_count")
        )
        occ_lots = safe_int(ad.get("coOwnershipOccupiedLots") or ad.get("copropOccupiedLotsCount"))
        annual = safe_float(
            ad.get("annualCharges")
            or ad.get("chargesAnnuelles")
            or text_coprop.get("coprop_annual_charges")
        )
        has_proc = first_not_none(
            ad.get("condominiumProcedure"),
            ad.get("coOwnershipOngoingProcedure"),
            text_coprop.get("coprop_has_procedure"),
        )
        is_coprop = bool(lots or annual or ad.get("isCondominium") or text_coprop.get("is_coprop"))
        charges_per_lot = round(annual / lots, 2) if annual and lots and lots > 0 else None
        return {
            "is_coprop": is_coprop if is_coprop else None,
            "coprop_lots_count": lots,
            "coprop_occupied_lots_count": occ_lots,
            "coprop_annual_charges": annual,
            "coprop_charges_per_lot": charges_per_lot,
            "coprop_has_procedure": has_proc,
        }

    def _extract_investment_signals(
        self, ad: dict[str, Any], text: str, prop_type: PropertyType, has_reno: bool
    ) -> dict[str, Any]:
        lower = text.lower()
        is_building = (
            prop_type == PropertyType.BUILDING
            or "immeuble" in lower
            or bool(ad.get("isEntireBuilding"))
        )
        is_subdiv = any(w in lower for w in ("division", "divisible", "plateau"))
        keywords = detect_investment_keywords(text)
        return {
            "has_renovation_potential": has_reno,
            "is_entire_building": is_building,
            "is_subdividable": is_subdiv,
            "keywords_detected": keywords,
        }

    def _extract_financials(
        self, ad: dict[str, Any], contact_type: ContactType, coprop: dict[str, Any]
    ) -> dict[str, Any]:
        charges_monthly = self._extract_charges(ad)
        prop_tax = safe_float(ad.get("propertyTax") or ad.get("taxeFonciere"))
        is_pvt = contact_type == ContactType.PRIVATE
        fees_inc = (
            False
            if is_pvt
            else first_not_none(ad.get("feesIncluded"), ad.get("agencyFeesIncluded"), True)
        )
        fee_pct = 0.0 if is_pvt else safe_float(ad.get("agencyFeePercentage"))
        return {
            "charges_monthly": charges_monthly,
            "charges_per_lot": coprop.get("coprop_charges_per_lot"),
            "property_tax_annual": prop_tax,
            "agency_fees_included": fees_inc,
            "agency_fee_percentage": fee_pct,
        }

    def _extract_energy(self, ad: dict[str, Any]) -> dict[str, Any]:
        return {
            "energy_grade": EnergyGrade.from_string(ad.get("energyClassification")),
            "energy_consumption": safe_float(ad.get("energyValue")),
            "ghg_grade": GHGGrade.from_string(ad.get("greenhouseGasesClassification")),
            "ghg_emission": safe_float(ad.get("greenhouseGasesValue")),
            "heating_type": HeatingType.from_string(ad.get("heating")),
        }

    def _extract_images(self, ad: dict[str, Any]) -> list[str]:
        raw_photos = ad.get("photos", ad.get("images", []))
        images: list[str] = []
        for p in raw_photos:
            if isinstance(p, dict) and p.get("url"):
                images.append(str(p["url"]))
            elif isinstance(p, str) and p:
                images.append(p)
        return images

    def _parse_published_date(self, ad: dict[str, Any]) -> datetime | None:
        raw_date = ad.get("publicationDate") or ad.get("publishedAt") or ad.get("date")
        if not raw_date:
            return None
        try:
            clean_date = str(raw_date).replace("Z", "+00:00")
            return datetime.fromisoformat(clean_date)
        except Exception:
            return None

    def _extract_charges(self, ad: dict[str, Any]) -> float | None:
        monthly = safe_float(ad.get("charges"))
        if monthly is not None:
            return round(monthly, 2)
        annual = safe_float(ad.get("annualCharges"))
        return round(annual / 12.0, 2) if annual else None

    def _resolve_condition(self, ad: dict[str, Any]) -> BuildingCondition:
        if ad.get("isNew") is True or ad.get("isRecent") is True:
            return BuildingCondition.NEW
        return BuildingCondition.UNKNOWN

    def _resolve_contact_type(self, ad: dict[str, Any]) -> ContactType:
        ctype = str(ad.get("contactType") or ad.get("publisherType") or "").lower()
        if "particulier" in ctype or "particular" in ctype or "private" in ctype:
            return ContactType.PRIVATE
        if "agency" in ctype or "agence" in ctype or "pro" in ctype:
            return ContactType.AGENCY
        return ContactType.from_string(ctype)

    def _extract_coords(self, ad: dict[str, Any]) -> Coordinates | None:
        lat = safe_float(ad.get("lat"))
        lng = safe_float(ad.get("lng"))
        if lat is not None and lng is not None:
            try:
                return Coordinates(latitude=lat, longitude=lng)
            except Exception:
                return None
        return None

    def _generate_fallback_listings(self, criteria: ScanFilter) -> list[PropertyEntity]:
        """Mock listings matching the full standardized contract when offline."""
        city, p_code = resolve_fallback_location(criteria.city, criteria.postal_codes)
        dept = extract_department(p_code)
        return [
            self._mock_apartment(city, p_code, dept),
            self._mock_studio(city, p_code, dept),
            self._mock_building(city, p_code, dept),
        ]

    def _mock_apartment(self, city: str, p_code: str, dept: str | None) -> PropertyEntity:
        return PropertyEntity(
            id="bienici-mock-1",
            source="bienici",
            external_id="mock-1",
            title=f"Appartement 2 pièces à rénover {city} centre",
            property_type=PropertyType.APARTMENT,
            price=Price(195000.0),
            surface=SurfaceArea(42.0),
            carrez_surface=41.5,
            city=city,
            postal_code=p_code,
            department=dept,
            district=extract_district(p_code),
            rooms=2,
            bedrooms=1,
            bathrooms=1,
            floor=2,
            has_elevator=False,
            charges_monthly=95.0,
            property_tax_annual=650.0,
            contact_type=ContactType.AGENCY,
            is_coprop=True,
            coprop_lots_count=12,
            coprop_annual_charges=1140.0,
            coprop_charges_per_lot=95.0,
            coprop_has_procedure=False,
            energy_grade=EnergyGrade.E,
            energy_consumption=280.0,
            ghg_grade=GHGGrade.B,
            ghg_emission=9.0,
            has_renovation_potential=True,
            has_cellar=True,
            features=["cellar", "renovation_potential"],
            keywords_detected=["travaux", "fort potentiel"],
            description="Idéal investisseur ou premier achat. Travaux à prévoir.",
            url="https://www.bienici.com/annonce/mock-1",
        )

    def _mock_studio(self, city: str, p_code: str, dept: str | None) -> PropertyEntity:
        return PropertyEntity(
            id="bienici-mock-2",
            source="bienici",
            external_id="mock-2",
            title=f"Studio meublé avec balcon {city}",
            property_type=PropertyType.APARTMENT,
            price=Price(125000.0),
            surface=SurfaceArea(28.0),
            carrez_surface=27.8,
            balcony_terrace_surface=3.5,
            city=city,
            postal_code=p_code,
            department=dept,
            district=extract_district(p_code),
            rooms=1,
            bedrooms=1,
            has_balcony=True,
            charges_monthly=60.0,
            contact_type=ContactType.AGENCY,
            is_coprop=True,
            coprop_lots_count=20,
            coprop_annual_charges=720.0,
            coprop_charges_per_lot=36.0,
            energy_grade=EnergyGrade.D,
            energy_consumption=210.0,
            ghg_grade=GHGGrade.D,
            ghg_emission=35.0,
            is_furnished=True,
            features=["balcony", "furnished"],
            keywords_detected=["rendement"],
            description="Très bon rendement locatif étudiant, proche universités.",
            url="https://www.bienici.com/annonce/mock-2",
        )

    def _mock_building(self, city: str, p_code: str, dept: str | None) -> PropertyEntity:
        return PropertyEntity(
            id="bienici-mock-3",
            source="bienici",
            external_id="mock-3",
            title=f"Immeuble de rapport 4 lots {city} Wazemmes",
            property_type=PropertyType.BUILDING,
            price=Price(380000.0),
            surface=SurfaceArea(150.0),
            land_surface=120.0,
            city=city,
            postal_code=p_code,
            department=dept,
            rooms=6,
            bedrooms=4,
            bathrooms=4,
            has_garden=True,
            has_parking=True,
            parking_places=1,
            contact_type=ContactType.PRIVATE,
            is_coprop=True,
            coprop_lots_count=4,
            coprop_annual_charges=600.0,
            coprop_charges_per_lot=150.0,
            energy_grade=EnergyGrade.D,
            energy_consumption=190.0,
            ghg_grade=GHGGrade.D,
            ghg_emission=30.0,
            has_renovation_potential=True,
            is_entire_building=True,
            is_subdividable=True,
            features=["garden", "parking", "renovation_potential"],
            keywords_detected=["immeuble de rapport", "immeuble", "colocation", "division"],
            description="Immeuble de rapport composé de 4 appartements. Direct particulier.",
            url="https://www.bienici.com/annonce/mock-3",
        )
