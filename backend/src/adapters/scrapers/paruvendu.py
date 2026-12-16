"""ParuVendu real estate portal scraper adapter implementing ListingSourcePort."""

import base64
import math
import re
from datetime import UTC, datetime
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup
from bs4.element import Tag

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
    standardize_postal_code,
)
from backend.src.core.entities.property import PropertyEntity
from backend.src.core.entities.value_objects import (
    BuildingCondition,
    ContactType,
    EnergyGrade,
    Price,
    PropertyType,
    SurfaceArea,
)
from backend.src.core.errors import ScrapingError
from backend.src.core.use_cases.scan_listings import ScanFilter

PARUVENDU_BASE_URL = "https://www.paruvendu.fr"
PARUVENDU_SEARCH_PATH = "/immobilier/vente/{slug}/"
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
}
PAGE_SIZE = 30
MAX_PAGES = 10
SUPPORTED_TYPES: tuple[PropertyType, ...] = (
    PropertyType.APARTMENT,
    PropertyType.HOUSE,
    PropertyType.BUILDING,
)
TYPE_TO_SLUG = {
    PropertyType.APARTMENT: "appartement",
    PropertyType.HOUSE: "maison",
    PropertyType.BUILDING: "immeuble",
}
_SURFACE_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*m\s*(?:²|2)", re.IGNORECASE)
_LOCATION_RE = re.compile(r"m\s*(?:²|2)\s+(.+)$", re.IGNORECASE)
_PAREN_DEPT_RE = re.compile(r"^(?P<city>.+?)\s*\((?P<dept>\d{2,3})\)$")
_PILL_RE = re.compile(r"^(\d+)\s*(pièces?|chambres?)$", re.IGNORECASE)
_DATE_RE = re.compile(r"\b(\d{2}/\d{2}/\d{4})\b")
_IMAGE_RE = re.compile(r"https://img\.paruvendu\.fr/media_ext/[^\s\"'<>\\]+")
_NOTE_ENERG_RE = re.compile(r"NoteEnerg_([A-G])")


class ParuVenduAdapter:
    """Scraper adapter for ParuVendu French real estate portal."""

    def __init__(self, timeout: float = 15.0) -> None:
        self._timeout = timeout

    async def fetch_listings(self, scan_filter: ScanFilter) -> list[PropertyEntity]:
        """Fetch and normalize ParuVendu listings scoped to an exact postal code."""
        criteria = scan_filter if isinstance(scan_filter, ScanFilter) else ScanFilter()
        postal_code = standardize_postal_code(first_postal_code(criteria.postal_codes))
        if len(postal_code) != 5:
            return []
        try:
            async with httpx.AsyncClient(headers=DEFAULT_HEADERS, timeout=self._timeout) as client:
                return await self._fetch_for_postal_code(client, criteria, postal_code)
        except ScrapingError:
            raise
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise ScrapingError(f"ParuVendu fetch failed: {exc}") from exc

    async def _fetch_for_postal_code(
        self, client: httpx.AsyncClient, criteria: ScanFilter, postal_code: str
    ) -> list[PropertyEntity]:
        property_types = self._resolve_property_types(criteria)
        if not property_types:
            return []
        per_type_limit = (
            criteria.limit
            if len(property_types) == 1
            else max(1, math.ceil(criteria.limit / len(property_types)))
        )
        collected: list[PropertyEntity] = []
        seen: set[str] = set()
        for property_type in property_types:
            listings = await self._fetch_type(
                client, criteria, postal_code, property_type, per_type_limit
            )
            for listing in listings:
                if listing.external_id in seen:
                    continue
                seen.add(listing.external_id)
                collected.append(listing)
                if len(collected) >= criteria.limit:
                    return collected
        return collected

    @staticmethod
    def _resolve_property_types(criteria: ScanFilter) -> list[PropertyType]:
        if criteria.property_type:
            parsed = PropertyType.from_string(criteria.property_type)
            return [parsed] if parsed in TYPE_TO_SLUG else []
        return list(SUPPORTED_TYPES)

    async def _fetch_type(
        self,
        client: httpx.AsyncClient,
        criteria: ScanFilter,
        postal_code: str,
        property_type: PropertyType,
        cap: int,
    ) -> list[PropertyEntity]:
        collected: list[PropertyEntity] = []
        seen: set[str] = set()
        url = urljoin(
            PARUVENDU_BASE_URL,
            PARUVENDU_SEARCH_PATH.format(slug=TYPE_TO_SLUG[property_type]),
        )
        for page in range(1, MAX_PAGES + 1):
            if len(collected) >= cap:
                break
            params: dict[str, str | int] = {"lo": postal_code}
            if page > 1:
                params["p"] = page
            response = await client.get(url, params=params)
            if response.status_code != 200:
                raise ScrapingError(
                    f"ParuVendu returned HTTP {response.status_code} for postal code {postal_code}"
                )
            listings = self.parse_listing_page(response.text, postal_code)
            new_on_page = 0
            for listing in listings:
                if listing.external_id in seen:
                    continue
                seen.add(listing.external_id)
                new_on_page += 1
                if listing.property_type not in SUPPORTED_TYPES:
                    continue
                if not criteria.matches_postal_code(listing.postal_code):
                    continue
                if not self._matches_criteria(listing, criteria):
                    continue
                collected.append(listing)
                if len(collected) >= cap:
                    break
            if new_on_page == 0 or len(listings) < PAGE_SIZE:
                break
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

    def parse_listing_page(self, html: str, postal_code: str) -> list[PropertyEntity]:
        """Parse server-rendered ParuVendu search cards into domain entities."""
        soup = BeautifulSoup(html, "html.parser")
        properties: list[PropertyEntity] = []
        for card in soup.select("div.blocAnnonce"):
            prop = self._map_card(card, postal_code)
            if prop is not None:
                properties.append(prop)
        return properties

    def _map_card(self, card: Tag, postal_code: str) -> PropertyEntity | None:
        try:
            return self._build_entity(card, postal_code)
        except (ValueError, TypeError):
            return None

    def _build_entity(self, card: Tag, postal_code: str) -> PropertyEntity | None:
        external_id = str(card.get("data-id") or "").strip()
        if not external_id:
            return None
        h3 = card.find("h3")
        if h3 is None:
            return None
        h3_text = re.sub(r"\s+", " ", h3.get_text(" ", strip=True)).strip()
        property_type = self._extract_property_type(card, h3_text)
        if property_type not in SUPPORTED_TYPES:
            return None
        url = self._extract_url(card)
        if not url:
            return None
        price = self._extract_price(card)
        surface = self._extract_surface(h3_text, card)
        if price is None or price <= 0 or surface is None or surface <= 0:
            return None
        city, parsed_dept = self._extract_location(h3_text, postal_code)
        department = extract_department(postal_code)
        if parsed_dept and department and parsed_dept != department:
            return None
        title = _SURFACE_RE.sub(lambda m: f"{m.group(1)} m²", h3_text, count=1)
        description = self._extract_description(card)
        text = f"{title} {description}"
        rooms, bedrooms = self._extract_room_counts(card)
        energy_grade, energy_consumption = self._extract_energy(card)
        published_at = self._extract_published_date(card)
        has_reno = detect_renovation_potential(text)
        coprop = extract_coprop_details(description)
        lower = text.lower()
        features = extract_features(
            description=description,
            has_renovation=has_reno,
        )
        return PropertyEntity(
            id=f"paruvendu-{external_id}",
            source="paruvendu",
            external_id=external_id,
            title=title,
            property_type=property_type,
            price=Price(price),
            surface=SurfaceArea(surface),
            city=city,
            postal_code=postal_code,
            department=department,
            district=extract_district(postal_code),
            url=url,
            rooms=rooms,
            bedrooms=bedrooms,
            contact_type=self._resolve_contact_type(card),
            building_condition=self._resolve_condition(text),
            raw_property_type=h3_text.split(" ", 1)[0] if h3_text else None,
            energy_grade=energy_grade,
            energy_consumption=energy_consumption,
            description=description,
            images=self._extract_images(card),
            features=features,
            has_renovation_potential=has_reno,
            is_entire_building=property_type == PropertyType.BUILDING or "immeuble" in lower,
            is_subdividable=any(word in lower for word in ("division", "divisible", "plateau")),
            keywords_detected=detect_investment_keywords(text),
            is_coprop=coprop.get("is_coprop"),
            coprop_lots_count=coprop.get("coprop_lots_count"),
            coprop_annual_charges=coprop.get("coprop_annual_charges"),
            coprop_has_procedure=coprop.get("coprop_has_procedure"),
            published_at=published_at,
            extra_attributes={"card_id": external_id},
        )

    @staticmethod
    def _extract_property_type(card: Tag, h3_text: str) -> PropertyType:
        label = h3_text.split(" ", 1)[0].lower() if h3_text else ""
        if "appartement" in label or "duplex" in label or "triplex" in label:
            return PropertyType.APARTMENT
        if "maison" in label or "villa" in label:
            return PropertyType.HOUSE
        if "immeuble" in label:
            return PropertyType.BUILDING
        for anchor in card.select("a[href]"):
            href = str(anchor.get("href") or "")
            if "/vente/appartement/" in href or "/vente/duplex-triplex/" in href:
                return PropertyType.APARTMENT
            if "/vente/maison/" in href:
                return PropertyType.HOUSE
            if "/vente/immeuble/" in href:
                return PropertyType.BUILDING
        return PropertyType.OTHER

    @staticmethod
    def _extract_url(card: Tag) -> str | None:
        for element in card.select("[data-o]"):
            encoded = str(element.get("data-o") or "")
            if not encoded:
                continue
            try:
                decoded = base64.b64decode(encoded).decode("utf-8").strip()
            except (ValueError, UnicodeDecodeError):
                continue
            if decoded.startswith("http") and "/pro/" not in decoded:
                return decoded
        for anchor in card.select("a[href]"):
            href = str(anchor.get("href") or "").strip()
            if not href or href.startswith("javascript"):
                continue
            if "/pro/" in href:
                continue
            if "/immobilier/vente/" in href or "/vente/" in href:
                return urljoin(PARUVENDU_BASE_URL, href)
        return None

    @staticmethod
    def _extract_price(card: Tag) -> float | None:
        price_el = card.select_one(".encoded-lnk")
        if price_el is None:
            return None
        text = price_el.get_text(" ", strip=True)
        match = re.search(r"(\d[\d\s\u00a0.,]*)", text)
        if not match:
            return None
        cleaned = match.group(1).replace(" ", "").replace("\u00a0", "")
        return safe_float(cleaned)

    @staticmethod
    def _extract_surface(h3_text: str, card: Tag) -> float | None:
        match = _SURFACE_RE.search(h3_text)
        if match:
            return safe_float(match.group(1))
        for anchor in card.select("a[title]"):
            title = str(anchor.get("title") or "")
            title_match = _SURFACE_RE.search(title)
            if title_match:
                return safe_float(title_match.group(1))
        return None

    @staticmethod
    def _extract_location(h3_text: str, postal_code: str) -> tuple[str, str | None]:
        match = _LOCATION_RE.search(h3_text)
        location = match.group(1).strip() if match else ""
        dept_match = _PAREN_DEPT_RE.match(location)
        if dept_match:
            return dept_match.group("city").strip(), dept_match.group("dept")
        city = location
        if extract_district(postal_code) is not None:
            city = re.sub(r"\s+\d+(?:er|e|ème)?$", "", city).strip()
        return city or "France", None

    @staticmethod
    def _extract_description(card: Tag) -> str:
        paragraph = card.select_one("p.text-justify") or card.select_one("p.line-clamp-5")
        if paragraph is None:
            return ""
        return clean_html_text(paragraph.get_text(" ", strip=True))

    @staticmethod
    def _extract_room_counts(card: Tag) -> tuple[int | None, int | None]:
        rooms: int | None = None
        bedrooms: int | None = None
        for element in card.select("li, span"):
            if element.find_parent("p") is not None:
                continue
            text = re.sub(r"\s+", " ", element.get_text(" ", strip=True)).strip()
            match = _PILL_RE.match(text)
            if not match:
                continue
            count = safe_int(match.group(1))
            label = match.group(2).lower()
            if label.startswith("pièce") and rooms is None:
                rooms = count
            elif label.startswith("chambre") and bedrooms is None:
                bedrooms = count
            if rooms is not None and bedrooms is not None:
                break
        return rooms, bedrooms

    @staticmethod
    def _extract_energy(card: Tag) -> tuple[EnergyGrade, float | None]:
        grade_el = card.select_one("span[class*='NoteEnerg_']")
        if grade_el is None:
            return EnergyGrade.UNKNOWN, None
        raw_classes: object = grade_el.get("class")
        if isinstance(raw_classes, str):
            classes = [raw_classes]
        elif isinstance(raw_classes, list):
            classes = [str(class_name) for class_name in raw_classes]
        else:
            classes = []
        grade = EnergyGrade.UNKNOWN
        for class_name in classes:
            match = _NOTE_ENERG_RE.search(str(class_name))
            if match:
                grade = EnergyGrade.from_string(match.group(1))
                break
        consumption: float | None = None
        external_id = str(card.get("data-id") or "")
        tooltip = card.find(id=f"conso-emission-{external_id}")
        if tooltip is not None:
            match = re.search(r"(\d+)\s*kWh", tooltip.get_text(" ", strip=True), re.IGNORECASE)
            if match:
                consumption = safe_float(match.group(1))
        return grade, consumption

    @staticmethod
    def _extract_published_date(card: Tag) -> datetime | None:
        text = card.get_text(" ", strip=True)
        match = _DATE_RE.search(text)
        if not match:
            return None
        try:
            return datetime.strptime(match.group(1), "%d/%m/%Y").replace(tzinfo=UTC)
        except ValueError:
            return None

    @staticmethod
    def _extract_images(card: Tag) -> list[str]:
        images: list[str] = []
        for match in _IMAGE_RE.finditer(str(card)):
            candidate = match.group(0).replace("&amp;", "&")
            if candidate not in images:
                images.append(candidate)
        return images

    @staticmethod
    def _resolve_contact_type(card: Tag) -> ContactType:
        if card.select_one("a[href*='/immobilier/pro/']") is not None:
            return ContactType.AGENCY
        text = card.get_text(" ", strip=True).lower()
        if "particulier" in text:
            return ContactType.PRIVATE
        return ContactType.OTHER

    @staticmethod
    def _resolve_condition(text: str) -> BuildingCondition:
        lower = text.lower()
        if "programme neuf" in lower or "neuf" in lower:
            return BuildingCondition.NEW
        return BuildingCondition.UNKNOWN
