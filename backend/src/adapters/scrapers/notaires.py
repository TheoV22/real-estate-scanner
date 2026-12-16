"""Notaires (immobilier.notaires.fr) scraper adapter implementing ListingSourcePort."""

import re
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
    first_postal_code,
    safe_float,
    safe_int,
    standardize_city,
    standardize_postal_code,
)
from backend.src.core.entities.property import PropertyEntity
from backend.src.core.entities.value_objects import (
    BuildingCondition,
    ContactType,
    Price,
    PropertyType,
    SurfaceArea,
)
from backend.src.core.errors import ScrapingError
from backend.src.core.use_cases.scan_listings import ScanFilter

NOTAIRES_BASE_URL = "https://www.immobilier.notaires.fr"
NOTAIRES_SUGGEST_URL = f"{NOTAIRES_BASE_URL}/pub-services/geo-consultation/v1/localites/suggestion"
NOTAIRES_SEARCH_URL = f"{NOTAIRES_BASE_URL}/pub-services/inotr-www-annonces/v1/annonces"
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": f"{NOTAIRES_BASE_URL}/",
}
PAGE_SIZE = 100
TYPE_BIEN_TO_PROPERTY_TYPE = {
    "APP": PropertyType.APARTMENT,
    "MAI": PropertyType.HOUSE,
    "IMM": PropertyType.BUILDING,
}
PROPERTY_TYPE_TO_TYPE_BIEN = {
    PropertyType.APARTMENT: "APP",
    PropertyType.HOUSE: "MAI",
    PropertyType.BUILDING: "IMM",
}
_TYPE_LABELS = {
    PropertyType.APARTMENT: "Appartement",
    PropertyType.HOUSE: "Maison",
    PropertyType.BUILDING: "Immeuble",
}
_LABEL_POSTAL_RE = re.compile(r"\s*\((\d{5})\)\s*$")
_ROOMS_RE = re.compile(r"\b(?:T|TYPE\s*)(\d+)\b", re.IGNORECASE)


class NotairesAdapter:
    """Scraper adapter for the French notaires property listings API."""

    def __init__(self, timeout: float = 15.0) -> None:
        self._timeout = timeout

    async def fetch_listings(self, scan_filter: ScanFilter) -> list[PropertyEntity]:
        """Fetch and normalize live notaires listings, never fabricating properties."""
        criteria = scan_filter if isinstance(scan_filter, ScanFilter) else ScanFilter()
        query = first_postal_code(criteria.postal_codes) or criteria.city
        if not query:
            return []
        try:
            async with httpx.AsyncClient(headers=DEFAULT_HEADERS, timeout=self._timeout) as client:
                localite_ids = await self._resolve_localites(client, criteria, query)
                if not localite_ids:
                    return []
                return await self._fetch_annonces(client, criteria, localite_ids)
        except ScrapingError:
            raise
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise ScrapingError(f"Notaires fetch failed: {exc}") from exc

    async def _resolve_localites(
        self, client: httpx.AsyncClient, criteria: ScanFilter, query: str
    ) -> list[str]:
        response = await client.get(NOTAIRES_SUGGEST_URL, params={"suggestion": query, "size": 10})
        if response.status_code != 200:
            raise ScrapingError(f"Notaires location lookup returned HTTP {response.status_code}")
        items = response.json()
        if not isinstance(items, list):
            raise ScrapingError("Notaires location lookup returned an unexpected payload")
        return self._select_localite_ids(items, criteria)

    @staticmethod
    def _select_localite_ids(items: list[Any], criteria: ScanFilter) -> list[str]:
        postal_code = first_postal_code(criteria.postal_codes)
        wanted_city = (criteria.city or "").strip().casefold()
        ids: list[str] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            value = item.get("valeur")
            if value is None:
                continue
            label = str(item.get("label") or "")
            if postal_code:
                match = _LABEL_POSTAL_RE.search(label)
                if not match or match.group(1) != postal_code:
                    continue
            else:
                city_label = _LABEL_POSTAL_RE.sub("", label).strip().casefold()
                if not wanted_city or city_label != wanted_city:
                    continue
            localite_id = str(value)
            if localite_id not in ids:
                ids.append(localite_id)
        return ids

    @staticmethod
    def _resolve_type_codes(criteria: ScanFilter) -> list[str]:
        if criteria.property_type:
            parsed = PropertyType.from_string(criteria.property_type)
            code = PROPERTY_TYPE_TO_TYPE_BIEN.get(parsed)
            return [code] if code else []
        return list(TYPE_BIEN_TO_PROPERTY_TYPE)

    async def _fetch_annonces(
        self, client: httpx.AsyncClient, criteria: ScanFilter, localite_ids: list[str]
    ) -> list[PropertyEntity]:
        type_codes = self._resolve_type_codes(criteria)
        if not type_codes:
            return []
        collected: list[PropertyEntity] = []
        seen: set[str] = set()
        page = 1
        while len(collected) < criteria.limit:
            params: dict[str, str | int] = {
                "offset": (page - 1) * PAGE_SIZE,
                "page": page,
                "parPage": PAGE_SIZE,
                "perimetre": 0,
                "typeBiens": ",".join(type_codes),
                "typeTransactions": "VENTE",
                "localites": ",".join(localite_ids),
            }
            response = await client.get(NOTAIRES_SEARCH_URL, params=params)
            if response.status_code != 200:
                raise ScrapingError(f"Notaires returned HTTP {response.status_code}")
            data = response.json()
            if not isinstance(data, dict):
                raise ScrapingError("Notaires returned an unexpected payload shape")
            raw_rows = data.get("annonceResumeDto", [])
            if not isinstance(raw_rows, list):
                raise ScrapingError("Notaires returned a non-list listings payload")
            if not raw_rows:
                break
            for row in raw_rows:
                if not isinstance(row, dict):
                    continue
                prop = self._map_row(row)
                if prop is None:
                    continue
                if not criteria.matches_postal_code(prop.postal_code):
                    continue
                if not self._matches_criteria(prop, criteria):
                    continue
                if prop.external_id in seen:
                    continue
                seen.add(prop.external_id)
                collected.append(prop)
                if len(collected) >= criteria.limit:
                    break
            total_pages = safe_int(data.get("nbPages")) or 1
            if page >= total_pages:
                break
            page += 1
        return collected

    @staticmethod
    def _matches_criteria(listing: PropertyEntity, criteria: ScanFilter) -> bool:
        if criteria.min_price is not None and listing.price.amount < criteria.min_price:
            return False
        if criteria.max_price is not None and listing.price.amount > criteria.max_price:
            return False
        if (
            criteria.min_surface is not None
            and listing.surface.square_meters < criteria.min_surface
        ):
            return False
        return True

    def parse_rows(self, raw_rows: list[Any]) -> list[PropertyEntity]:
        """Map notaires search rows into normalized domain entities."""
        properties: list[PropertyEntity] = []
        for row in raw_rows:
            if not isinstance(row, dict):
                continue
            prop = self._map_row(row)
            if prop is not None:
                properties.append(prop)
        return properties

    def _map_row(self, row: dict[str, Any]) -> PropertyEntity | None:
        try:
            return self._build_entity(row)
        except (ValueError, TypeError):
            return None

    def _build_entity(self, row: dict[str, Any]) -> PropertyEntity | None:
        external_id = str(row.get("annonceId") or row.get("id") or "").strip()
        if not external_id:
            return None
        status = str(row.get("statut") or "LIGNE").upper()
        if status and status != "LIGNE":
            return None
        transaction = str(row.get("typeTransaction") or "VENTE").upper()
        if transaction and transaction != "VENTE":
            return None
        if str(row.get("viager") or "NON").upper() == "OUI":
            return None
        property_type = TYPE_BIEN_TO_PROPERTY_TYPE.get(str(row.get("typeBien") or "").upper())
        if property_type is None:
            return None
        price = safe_float(row.get("prixAffiche"))
        surface = safe_float(row.get("surface"))
        if price is None or price <= 0 or surface is None or surface <= 0:
            return None
        postal_code = standardize_postal_code(row.get("codePostal"))
        city = self._extract_city(row)
        description = clean_html_text(row.get("descriptionFr"))
        rooms = self._extract_rooms(row, description)
        bedrooms = self._extract_bedrooms(row)
        text = f"{_TYPE_LABELS[property_type]} {city} {description}"
        has_reno = detect_renovation_potential(text)
        features = extract_features(description=description, has_renovation=has_reno)
        coprop = extract_coprop_details(description)
        land_surface = safe_float(row.get("surfaceTerrain"))
        if land_surface is not None and land_surface <= 0:
            land_surface = None
        url = str(row.get("urlDetailAnnonceFr") or "").strip()
        if not url:
            url = f"{NOTAIRES_BASE_URL}/fr/annonce-immo/vente/{external_id}"
        image = str(row.get("urlPhotoPrincipale") or "").strip()
        return PropertyEntity(
            id=f"notaires-{external_id}",
            source="notaires",
            external_id=external_id,
            title=self._build_title(property_type, rooms, city, postal_code),
            property_type=property_type,
            price=Price(price),
            surface=SurfaceArea(surface),
            city=city,
            postal_code=postal_code,
            department=str(row.get("inseeDepartement") or extract_department(postal_code) or "")
            or None,
            region=self._optional_text(row.get("regionNom")),
            district=extract_district(postal_code),
            neighborhood=self._optional_text(row.get("quartierNom")),
            insee_code=self._optional_text(row.get("inseeCommune")),
            url=url,
            rooms=rooms,
            bedrooms=bedrooms,
            land_surface=land_surface,
            raw_property_type=str(row.get("typeBien") or "") or None,
            building_condition=(
                BuildingCondition.NEW
                if str(row.get("ancienNeuf") or "").upper() == "NEUF"
                else BuildingCondition.UNKNOWN
            ),
            contact_type=ContactType.OTHER,
            description=description,
            images=[image] if image else [],
            features=features,
            has_renovation_potential=has_reno,
            is_entire_building=property_type == PropertyType.BUILDING
            or "immeuble" in description.lower(),
            is_subdividable=any(
                word in description.lower() for word in ("division", "divisible", "plateau")
            ),
            keywords_detected=detect_investment_keywords(text),
            is_coprop=coprop.get("is_coprop"),
            coprop_lots_count=coprop.get("coprop_lots_count"),
            coprop_annual_charges=coprop.get("coprop_annual_charges"),
            coprop_has_procedure=coprop.get("coprop_has_procedure"),
            published_at=self._parse_published_date(row.get("dateCreation")),
            extra_attributes={
                "reference": row.get("reference"),
                "prix_total": safe_float(row.get("prixTotal")),
                "emoluments": safe_float(row.get("emoluments")),
                "pourcentage_emoluments": safe_float(row.get("pourcentageEmoluments")),
                "redevable_emoluments": row.get("redevableEmoluments"),
                "variation": row.get("variation"),
                "ancien_neuf": row.get("ancienNeuf"),
                "nb_photo": safe_int(row.get("nbPhoto")),
            },
        )

    @staticmethod
    def _extract_city(row: dict[str, Any]) -> str:
        commune = str(row.get("communeNom") or "").strip()
        if commune:
            return standardize_city(commune)
        return standardize_city(row.get("localiteNom"))

    @staticmethod
    def _extract_rooms(row: dict[str, Any], description: str) -> int | None:
        pieces = safe_int(row.get("nbPieces"))
        if pieces is not None and pieces > 0:
            return pieces
        match = _ROOMS_RE.search(description[:240])
        if match:
            parsed = safe_int(match.group(1))
            if parsed is not None and 1 <= parsed <= 10:
                return parsed
        return None

    @staticmethod
    def _extract_bedrooms(row: dict[str, Any]) -> int | None:
        bedrooms = safe_int(row.get("nbChambres"))
        return bedrooms if bedrooms is not None and bedrooms > 0 else None

    @staticmethod
    def _build_title(
        property_type: PropertyType, rooms: int | None, city: str, postal_code: str
    ) -> str:
        label = _TYPE_LABELS[property_type]
        if rooms:
            label = f"{label} {rooms} pièces"
        location = f"{city} ({postal_code})" if postal_code else city
        return f"{label} à {location}"

    @staticmethod
    def _optional_text(value: Any) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        if not text or text.upper() == "INCONNU":
            return None
        return text

    @staticmethod
    def _parse_published_date(raw_date: Any) -> datetime | None:
        if not raw_date:
            return None
        try:
            return datetime.fromisoformat(str(raw_date).replace("Z", "+00:00"))
        except ValueError:
            return None
