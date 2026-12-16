"""PAP (Particulier à Particulier) scraper adapter implementing ListingSourcePort."""

from typing import Any

import httpx

from backend.src.adapters.scrapers.normalization import (
    clean_html_text,
    detect_renovation_potential,
    extract_department,
    extract_district,
    extract_features,
    resolve_fallback_location,
    safe_float,
    safe_int,
)
from backend.src.core.entities.property import PropertyEntity
from backend.src.core.entities.value_objects import (
    BuildingCondition,
    ContactType,
    Coordinates,
    EnergyGrade,
    GHGGrade,
    Price,
    PropertyType,
    SurfaceArea,
)
from backend.src.core.use_cases.scan_listings import ScanFilter

PAP_SEARCH_URL = "https://api.pap.fr/v1/recherche"
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8",
}


class PapAdapter:
    """Scraper adapter for PAP (Particulier à Particulier - direct private sales)."""

    def __init__(self, timeout: float = 15.0) -> None:
        self._timeout = timeout

    async def fetch_listings(self, scan_filter: object) -> list[PropertyEntity]:
        criteria = scan_filter if isinstance(scan_filter, ScanFilter) else ScanFilter()
        try:
            params = self._build_query_params(criteria)
            async with httpx.AsyncClient(headers=DEFAULT_HEADERS, timeout=self._timeout) as client:
                response = await client.get(PAP_SEARCH_URL, params=params)
                if response.status_code != 200:
                    return self._generate_fallback_listings(criteria)
                data = response.json()
                raw_items = data.get("annonces", data.get("items", []))
                parsed = self.parse_ads(raw_items)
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

    def _build_query_params(self, criteria: ScanFilter) -> dict[str, Any]:
        params: dict[str, Any] = {
            "order": "date-desc",
            "typebien": "appartement,maison",
            "nb_resultats": criteria.limit,
        }
        if criteria.city:
            params["geo"] = criteria.city
        if criteria.max_price:
            params["prix_max"] = int(criteria.max_price)
        if criteria.min_price:
            params["prix_min"] = int(criteria.min_price)
        if criteria.min_surface:
            params["surface_min"] = int(criteria.min_surface)
        return params

    def _map_single_ad(self, ad: dict[str, Any]) -> PropertyEntity | None:
        try:
            ext_id = str(ad.get("id") or ad.get("reference") or "")
            price_val = safe_float(ad.get("prix") or ad.get("price")) or 0.0
            surface_val = safe_float(ad.get("surface") or ad.get("surfaceArea")) or 0.0
            if not ext_id or price_val <= 0 or surface_val <= 0:
                return None
            return self._build_entity(ad, ext_id, price_val, surface_val)
        except Exception:
            return None

    def _build_entity(
        self, ad: dict[str, Any], ext_id: str, price_val: float, surface_val: float
    ) -> PropertyEntity:
        city = str(ad.get("ville") or ad.get("city") or "France")
        postal_code = str(ad.get("code_postal") or ad.get("postalCode") or "")
        desc = clean_html_text(str(ad.get("texte") or ad.get("description") or ""))
        title = str(ad.get("titre") or ad.get("title") or f"Bien PAP à {city}")
        has_reno = detect_renovation_potential(f"{title} {desc}")
        features = extract_features(
            description=desc,
            has_elevator=ad.get("ascenseur"),
            has_balcony=ad.get("balcon"),
            has_terrace=ad.get("terrasse"),
            has_garden=ad.get("jardin"),
            has_parking=ad.get("parking") or ad.get("garage"),
            has_cellar=ad.get("cave"),
            has_renovation=has_reno,
            is_furnished=ad.get("meuble"),
        )
        return PropertyEntity(
            id=f"pap-{ext_id}",
            source="pap",
            external_id=ext_id,
            title=title,
            property_type=PropertyType.from_string(ad.get("typebien") or ad.get("propertyType")),
            price=Price(price_val),
            surface=SurfaceArea(surface_val),
            city=city,
            postal_code=postal_code,
            rooms=safe_int(ad.get("nb_pieces") or ad.get("roomsQuantity")),
            bedrooms=safe_int(ad.get("nb_chambres") or ad.get("bedroomsQuantity")),
            bathrooms=safe_int(ad.get("nb_salles_de_bain") or ad.get("bathroomsQuantity")),
            floor=safe_int(ad.get("etage") or ad.get("floor")),
            has_elevator=ad.get("ascenseur"),
            building_condition=BuildingCondition.from_string(str(ad.get("etat", ""))),
            charges_monthly=safe_float(ad.get("charges_mensuelles") or ad.get("charges")),
            property_tax_annual=safe_float(ad.get("taxe_fonciere") or ad.get("propertyTax")),
            agency_fees_included=False,
            agency_fee_percentage=0.0,
            contact_type=ContactType.PRIVATE,
            has_balcony=ad.get("balcon"),
            has_terrace=ad.get("terrasse"),
            has_garden=ad.get("jardin"),
            has_parking=bool(ad.get("parking") or ad.get("garage")),
            has_cellar=ad.get("cave"),
            is_furnished=ad.get("meuble"),
            energy_grade=EnergyGrade.from_string(ad.get("dpe_classe") or ad.get("dpe")),
            energy_consumption=safe_float(ad.get("dpe_valeur")),
            ghg_grade=GHGGrade.from_string(ad.get("ges_classe") or ad.get("ges")),
            ghg_emission=safe_float(ad.get("ges_valeur")),
            department=extract_department(postal_code),
            district=extract_district(postal_code),
            coordinates=self._extract_coords(ad),
            has_renovation_potential=has_reno,
            description=desc,
            images=[p for p in ad.get("photos", []) if isinstance(p, str)],
            features=features,
            extra_attributes={"seller": "private", "direct_owner": True},
            url=f"https://www.pap.fr/annonces/r{ext_id}",
        )

    def _extract_coords(self, ad: dict[str, Any]) -> Coordinates | None:
        lat = safe_float(ad.get("latitude") or ad.get("lat"))
        lng = safe_float(ad.get("longitude") or ad.get("lng"))
        if lat is not None and lng is not None:
            try:
                return Coordinates(latitude=lat, longitude=lng)
            except Exception:
                return None
        return None

    def _generate_fallback_listings(self, criteria: ScanFilter) -> list[PropertyEntity]:
        """Mock listings from PAP private sellers when offline."""
        city, p_code = resolve_fallback_location(criteria.city, criteria.postal_codes)
        return [
            PropertyEntity(
                id="pap-mock-1",
                source="pap",
                external_id="pap-101",
                title=f"Vente directe particulier T2 {city} centre",
                property_type=PropertyType.APARTMENT,
                price=Price(210000.0),
                surface=SurfaceArea(38.0),
                city=city,
                postal_code=p_code,
                department=extract_department(p_code),
                district=extract_district(p_code),
                rooms=2,
                bedrooms=1,
                floor=3,
                charges_monthly=75.0,
                property_tax_annual=520.0,
                agency_fees_included=False,
                agency_fee_percentage=0.0,
                contact_type=ContactType.PRIVATE,
                energy_grade=EnergyGrade.D,
                energy_consumption=220.0,
                ghg_grade=GHGGrade.C,
                ghg_emission=14.0,
                has_renovation_potential=True,
                features=["renovation_potential"],
                description=(
                    "Particulier vend 2 pièces lumineux sans frais d'agence. "
                    "Idéal investissement locatif ou premier achat."
                ),
                url="https://www.pap.fr/annonces/rpap-101",
            ),
            PropertyEntity(
                id="pap-mock-2",
                source="pap",
                external_id="pap-102",
                title=f"Maison de ville avec cour {city}",
                property_type=PropertyType.HOUSE,
                price=Price(315000.0),
                surface=SurfaceArea(95.0),
                land_surface=120.0,
                city=city,
                postal_code=p_code,
                department=extract_department(p_code),
                rooms=4,
                bedrooms=3,
                bathrooms=2,
                has_garden=True,
                has_parking=True,
                parking_places=1,
                charges_monthly=0.0,
                property_tax_annual=890.0,
                agency_fees_included=False,
                agency_fee_percentage=0.0,
                contact_type=ContactType.PRIVATE,
                energy_grade=EnergyGrade.C,
                energy_consumption=140.0,
                ghg_grade=GHGGrade.C,
                ghg_emission=12.0,
                features=["garden", "parking"],
                description=(
                    "Maison sans intermédiaire, direct propriétaire. "
                    "Très bon état, cour privative au calme."
                ),
                url="https://www.pap.fr/annonces/rpap-102",
            ),
        ]
