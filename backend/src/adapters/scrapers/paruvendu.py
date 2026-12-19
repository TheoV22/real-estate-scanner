"""ParuVendu real estate portal scraper adapter implementing ListingSourcePort."""

import base64
import math
import re
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any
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
    extract_proximity,
    first_postal_code,
    is_blocked_response,
    merge_profile_into_entity,
    merge_profiles,
    parse_fr_datetime,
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
    EnergyGrade,
    GHGGrade,
    HeatingType,
    Price,
    PropertyType,
    SurfaceArea,
)
from backend.src.core.errors import PortalBlockedError, ScrapingError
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

    source_name = "paruvendu"
    detail_delay_seconds = 3.0

    def __init__(self, timeout: float = 15.0) -> None:
        self._timeout = timeout

    async def fetch_raw_listings(self, scan_filter: ScanFilter) -> list[RawListing]:
        """Fetch complete ParuVendu search cards, preserving every extractable field."""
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

    async def fetch_listings(self, scan_filter: ScanFilter) -> list[PropertyEntity]:
        """Fetch and normalize ParuVendu listings scoped to an exact postal code."""
        criteria = scan_filter if isinstance(scan_filter, ScanFilter) else ScanFilter()
        listings: list[PropertyEntity] = []
        for raw in await self.fetch_raw_listings(criteria):
            listing = self.map_raw_listing(raw)
            if listing is None or listing.property_type not in SUPPORTED_TYPES:
                continue
            if not criteria.matches_postal_code(listing.postal_code):
                continue
            if not self._matches_criteria(listing, criteria):
                continue
            listings.append(listing)
        return listings

    async def _fetch_for_postal_code(
        self, client: httpx.AsyncClient, criteria: ScanFilter, postal_code: str
    ) -> list[RawListing]:
        property_types = self._resolve_property_types(criteria)
        if not property_types:
            return []
        per_type_limit = (
            criteria.limit
            if len(property_types) == 1
            else max(1, math.ceil(criteria.limit / len(property_types)))
        )
        collected: list[RawListing] = []
        seen: set[str] = set()
        for property_type in property_types:
            raw_listings = await self._fetch_type(
                client, criteria, postal_code, property_type, per_type_limit
            )
            for raw in raw_listings:
                if raw.external_id in seen:
                    continue
                seen.add(raw.external_id)
                collected.append(raw)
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
    ) -> list[RawListing]:
        collected: list[RawListing] = []
        seen: set[str] = set()
        mapped_count = 0
        url = urljoin(
            PARUVENDU_BASE_URL,
            PARUVENDU_SEARCH_PATH.format(slug=TYPE_TO_SLUG[property_type]),
        )
        for page in range(1, MAX_PAGES + 1):
            if mapped_count >= cap:
                break
            params: dict[str, str | int] = {"lo": postal_code}
            if page > 1:
                params["p"] = page
            response = await client.get(url, params=params)
            if response.status_code != 200:
                raise ScrapingError(
                    f"ParuVendu returned HTTP {response.status_code} for postal code {postal_code}"
                )
            raw_cards = self.parse_raw_listing_page(response.text, postal_code)
            new_on_page = 0
            for raw in raw_cards:
                if raw.external_id in seen:
                    continue
                seen.add(raw.external_id)
                new_on_page += 1
                collected.append(raw)
                listing = self.map_raw_listing(raw)
                if (
                    listing is not None
                    and listing.property_type in SUPPORTED_TYPES
                    and criteria.matches_postal_code(listing.postal_code)
                    and self._matches_criteria(listing, criteria)
                ):
                    mapped_count += 1
                if mapped_count >= cap:
                    break
            if new_on_page == 0 or len(raw_cards) < PAGE_SIZE:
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

    def parse_raw_listing_page(self, html: str, postal_code: str) -> list[RawListing]:
        """Parse search cards into complete raw payloads before normalization."""
        soup = BeautifulSoup(html, "html.parser")
        raw_listings: list[RawListing] = []
        for card in soup.select("div.blocAnnonce"):
            payload = self._extract_raw_card(card, postal_code)
            if payload is None:
                continue
            external_id = str(payload.get("card_id") or "")
            if not external_id:
                continue
            raw_listings.append(
                RawListing(
                    source="paruvendu",
                    external_id=external_id,
                    url=self._optional_str(payload.get("url")),
                    payload=payload,
                )
            )
        return raw_listings

    def parse_listing_page(self, html: str, postal_code: str) -> list[PropertyEntity]:
        """Parse server-rendered ParuVendu search cards into domain entities."""
        properties: list[PropertyEntity] = []
        for raw in self.parse_raw_listing_page(html, postal_code):
            prop = self.map_raw_listing(raw)
            if prop is not None:
                properties.append(prop)
        return properties

    def map_raw_listing(self, raw: RawListing) -> PropertyEntity | None:
        """Normalize one stored ParuVendu card into a domain entity."""
        if raw.source != "paruvendu":
            return None
        try:
            return self._build_entity(raw.payload)
        except (ValueError, TypeError):
            return None

    async def fetch_detail(self, raw: RawListing) -> RawListing:
        """Fetch and structure one ParuVendu detail page (never raw HTML storage)."""
        if raw.source != "paruvendu":
            raise ScrapingError(f"ParuVendu adapter cannot enrich source {raw.source}")
        if not raw.url:
            raise ScrapingError(f"ParuVendu detail URL missing for {raw.external_id}")
        try:
            async with httpx.AsyncClient(headers=DEFAULT_HEADERS, timeout=self._timeout) as client:
                response = await client.get(raw.url)
        except httpx.HTTPError as exc:
            raise ScrapingError(f"ParuVendu detail fetch failed: {exc}") from exc
        if is_blocked_response(response.status_code, response.text):
            raise PortalBlockedError(
                f"ParuVendu detail blocked (HTTP {response.status_code}) for {raw.external_id}"
            )
        if response.status_code != 200:
            raise ScrapingError(
                f"ParuVendu detail returned HTTP {response.status_code} for {raw.external_id}"
            )
        return raw.with_detail(self.parse_detail_html(response.text))

    def apply_detail(self, raw: RawListing, entity: PropertyEntity) -> PropertyEntity:
        """Merge a structured detail payload into the summary property entity."""
        if raw.source != "paruvendu" or not isinstance(raw.detail_payload, dict):
            return entity
        detail = raw.detail_payload
        profile = self._detail_profile(detail, entity, raw.detail_fetched_at)
        merged = merge_profiles(entity.investment, profile)
        description = self._optional_str(detail.get("description")) or entity.description
        images = [
            str(image) for image in detail.get("images") or [] if isinstance(image, str) and image
        ] or entity.images
        has_reno = detect_renovation_potential(description) or bool(merged.work_to_do)
        features = extract_features(
            description=description,
            has_elevator=merged.has_elevator,
            has_balcony=merged.has_balcony,
            has_terrace=merged.has_terrace,
            has_garden=merged.has_garden,
            has_parking=merged.has_parking,
            has_cellar=merged.has_cellar,
            has_renovation=has_reno,
            is_furnished=merged.is_furnished,
        )
        if merged.has_pool:
            features.append("pool")
        if merged.has_air_conditioning:
            features.append("air_conditioning")
        if merged.has_fiber:
            features.append("fiber")
        enriched = merge_profile_into_entity(
            entity,
            merged,
            description=description or None,
            images=images or None,
            features=sorted(set(features)),
        )
        updates: dict[str, Any] = {"investment": merged}
        if has_reno:
            updates["has_renovation_potential"] = True
        if merged.detail_fetched_at is not None:
            updates["investment"] = replace(merged, detail_fetched_at=merged.detail_fetched_at)
        return replace(enriched, **updates)

    def _summary_profile(
        self,
        payload: dict[str, Any],
        description: str,
        has_reno: bool,
    ) -> InvestmentProfile:
        coprop = extract_coprop_details(description)
        annual_charges = coprop.get("coprop_annual_charges")
        seller = self._optional_str(payload.get("contact_type"))
        contact = ContactType.from_string(seller)
        seller_type = {ContactType.AGENCY: "agency", ContactType.PRIVATE: "private"}.get(contact)
        return InvestmentProfile(
            detail_url=self._optional_str(payload.get("url")),
            charges_monthly=round(annual_charges / 12, 2) if annual_charges else None,
            coprop_annual_charges=annual_charges,
            is_coprop=coprop.get("is_coprop"),
            coprop_lots_count=coprop.get("coprop_lots_count"),
            coprop_has_procedure=coprop.get("coprop_has_procedure"),
            energy_grade=EnergyGrade.from_string(self._optional_str(payload.get("energy_grade"))),
            energy_consumption=safe_float(payload.get("energy_consumption")),
            work_to_do=True if has_reno else None,
            rooms=safe_int(payload.get("rooms")),
            bedrooms=safe_int(payload.get("bedrooms")),
            seller_type=seller_type,
            proximity=tuple(extract_proximity(description)),
        )

    def _detail_profile(
        self,
        detail: dict[str, Any],
        entity: PropertyEntity,
        fetched_at: datetime | None,
    ) -> InvestmentProfile:
        chars = self._as_dict(detail.get("characteristics"))
        copro = self._as_dict(detail.get("copro"))
        energy = self._as_dict(detail.get("energy"))
        contact = self._as_dict(detail.get("contact"))
        description = self._optional_str(detail.get("description")) or entity.description
        has_reno = detect_renovation_potential(description)
        condition_raw = self._optional_str(chars.get("condition")) or ""
        condition = BuildingCondition.from_string(condition_raw)
        if condition is BuildingCondition.UNKNOWN and has_reno:
            condition = BuildingCondition.TO_RENOVATE
        work_to_do: bool | None
        if has_reno or condition is BuildingCondition.TO_RENOVATE:
            work_to_do = True
        elif condition in (BuildingCondition.NEW, BuildingCondition.GOOD):
            work_to_do = False
        else:
            work_to_do = None
        annual_charges = safe_float(copro.get("annual_charges"))
        fees_target = self._normalize_fees_charged_to(detail.get("fees_charged_to"))
        seller_type = self._optional_str(contact.get("seller_type"))
        return InvestmentProfile(
            detail_fetched_at=fetched_at,
            detail_url=entity.url,
            reference=self._optional_str(detail.get("reference")),
            fees_charged_to=fees_target,
            charges_monthly=round(annual_charges / 12, 2) if annual_charges else None,
            coprop_annual_charges=annual_charges,
            is_coprop=safe_bool(copro.get("is_coprop")),
            coprop_lots_count=safe_int(copro.get("lots_count")),
            coprop_has_procedure=safe_bool(copro.get("has_procedure")),
            coprop_procedure_details=self._optional_str(copro.get("procedure_details")),
            energy_grade=EnergyGrade.from_string(self._optional_str(energy.get("grade"))),
            energy_consumption=safe_float(energy.get("consumption")),
            ghg_grade=GHGGrade.from_string(self._optional_str(energy.get("ghg_grade"))),
            ghg_emission=safe_float(energy.get("ghg_emission")),
            dpe_date=self._optional_str(energy.get("dpe_date")),
            heating_type=HeatingType.from_string(self._optional_str(chars.get("heating"))),
            work_to_do=work_to_do,
            land_surface=safe_float(chars.get("land_surface")),
            rooms=safe_int(chars.get("rooms")),
            bedrooms=safe_int(chars.get("bedrooms")),
            bathrooms=safe_int(chars.get("bathrooms")),
            shower_rooms=safe_int(chars.get("shower_rooms")),
            toilets=safe_int(chars.get("toilets")),
            floor=safe_int(chars.get("floor")),
            construction_year=safe_int(chars.get("construction_year")),
            building_condition=condition,
            exposure=self._optional_str(chars.get("exposure")),
            has_elevator=safe_bool(chars.get("has_elevator")),
            has_balcony=safe_bool(chars.get("has_balcony")),
            balcony_surface=safe_float(chars.get("balcony_surface")),
            has_terrace=safe_bool(chars.get("has_terrace")),
            terrace_surface=safe_float(chars.get("terrace_surface")),
            has_garden=safe_bool(chars.get("has_garden")),
            garden_surface=safe_float(chars.get("garden_surface")),
            has_parking=safe_bool(chars.get("has_parking")),
            parking_places=safe_int(chars.get("parking_places")),
            has_garage=safe_bool(chars.get("has_garage")),
            has_cellar=safe_bool(chars.get("has_cellar")),
            is_furnished=safe_bool(chars.get("is_furnished")),
            has_pool=safe_bool(chars.get("has_pool")),
            has_air_conditioning=safe_bool(chars.get("has_air_conditioning")),
            is_duplex=safe_bool(chars.get("is_duplex")),
            has_fiber=safe_bool(chars.get("has_fiber")),
            has_georisques_mention=safe_bool(detail.get("has_georisques_mention")),
            proximity=tuple(extract_proximity(description)),
            agency_name=self._optional_str(contact.get("agency_name")),
            seller_type=seller_type,
            has_contact_email=safe_bool(contact.get("has_email")),
            has_contact_phone=safe_bool(contact.get("has_phone")),
        )

    @staticmethod
    def _as_dict(value: Any) -> dict[str, Any]:
        return value if isinstance(value, dict) else {}

    @staticmethod
    def _normalize_fees_charged_to(value: Any) -> str | None:
        text = str(value or "").strip().lower()
        if text in {"vendeur", "seller"}:
            return "seller"
        if text in {"acquereur", "acquéreur", "acheteur", "purchaser"}:
            return "purchaser"
        return text or None

    def parse_detail_html(self, html: str) -> dict[str, Any]:
        """Extract a compact JSON-safe detail payload from a ParuVendu detail page."""
        soup = BeautifulSoup(html, "html.parser")
        raw_lines = [re.sub(r"\s+", " ", line).strip() for line in soup.get_text("\n").splitlines()]
        lines = [line for line in raw_lines if line]
        short_lines = [line for line in lines if len(line) <= 160]
        description = self._extract_detail_description(soup)
        reference = self._extract_detail_reference(soup, lines)
        updated_at = self._extract_date_line(
            lines, r"Mise à jour\s+(\d{2}/\d{2}/\d{4}(?:\s+à\s+\d{2}:\d{2})?)"
        )
        published_at = self._extract_date_line(
            lines, r"Publication\s+(\d{2}/\d{2}/\d{4}(?:\s+à\s+\d{2}:\d{2})?)"
        )
        copro_text = " ".join(lines)
        is_coprop = self._regex_bool(copro_text, r"Bien En copropriété\s*:\s*(oui|non)")
        lots = self._regex_int(copro_text, r"Nombre de lots de la copropriété\s*:\s*(\d+)")
        charges = self._regex_float(
            copro_text,
            r"(?:Montant moyen des Charges annuelles|Charges annuelles)"
            r"\s*:\s*([\d\s\u00a0.,]+?)\s*€",
        )
        procedure = self._regex_bool(
            copro_text,
            r"Procédure sur le Syndicat des copropriétaires\s*:\s*(oui|non)",
        )
        procedure_details = None
        if procedure:
            procedure_details = next(
                (line for line in short_lines if "procédure" in line.lower() and len(line) > 45),
                None,
            )
        fees_charged_to = None
        fees_match = re.search(
            r"Honoraires à la charge du\s+(Vendeur|Acquéreur|Acheteur)",
            copro_text,
            re.IGNORECASE,
        )
        if fees_match:
            fees_charged_to = fees_match.group(1)
        characteristics = self._parse_detail_characteristics(lines, short_lines, soup)
        energy = self._parse_detail_energy(soup, lines)
        contact = self._parse_detail_contact(soup, lines)
        images: list[str] = []
        for match in _IMAGE_RE.finditer(html):
            candidate = match.group(0).replace("&amp;", "&")
            if candidate not in images:
                images.append(candidate)
        title = ""
        h1 = soup.find("h1")
        if h1 is not None:
            title = re.sub(r"\s+", " ", h1.get_text(" ", strip=True)).strip()
        return {
            "title": title or None,
            "description": description or None,
            "reference": reference,
            "updated_at": updated_at.isoformat() if updated_at else None,
            "published_at": published_at.isoformat() if published_at else None,
            "fees_charged_to": fees_charged_to,
            "copro": {
                "is_coprop": is_coprop,
                "lots_count": lots,
                "annual_charges": charges,
                "has_procedure": procedure,
                "procedure_details": procedure_details,
            },
            "characteristics": characteristics,
            "energy": energy,
            "contact": contact,
            "images": images,
            "has_georisques_mention": "georisques" in copro_text.lower(),
        }

    @staticmethod
    def _extract_detail_description(soup: BeautifulSoup) -> str:
        node = soup.select_one("#txtAnnonceTrunc")
        candidates: list[str] = []
        if node is not None:
            candidates.append(clean_html_text(node.decode_contents()))
        meta = soup.find("meta", attrs={"name": "description"})
        content: Any = meta.get("content") if meta is not None else None
        if isinstance(content, str):
            candidates.append(clean_html_text(content))
        return max((c for c in candidates if c), key=len, default="")

    @staticmethod
    def _extract_detail_reference(soup: BeautifulSoup, lines: list[str]) -> str | None:
        joined = " ".join(lines)
        match = re.search(
            r"Réf\.\s*annonce(?:\s+ParuVendu)?\s*:?\s*([A-Za-z0-9]+)",
            joined,
        )
        if match and match.group(1).lower() != "annonce":
            return match.group(1)
        match = re.search(r"Réf\.\s*:?\s*([A-Za-z0-9]+)", joined)
        if match and match.group(1).lower() != "annonce":
            return match.group(1)
        return None

    @staticmethod
    def _extract_date_line(lines: list[str], pattern: str) -> datetime | None:
        for candidate in [*lines, " ".join(lines)]:
            match = re.search(pattern, candidate)
            if match:
                parsed = parse_fr_datetime(match.group(1))
                if parsed is not None:
                    return parsed
        return None

    @staticmethod
    def _regex_bool(text: str, pattern: str) -> bool | None:
        match = re.search(pattern, text, re.IGNORECASE)
        return safe_bool(match.group(1)) if match else None

    @staticmethod
    def _regex_int(text: str, pattern: str) -> int | None:
        match = re.search(pattern, text, re.IGNORECASE)
        return safe_int(match.group(1)) if match else None

    @staticmethod
    def _regex_float(text: str, pattern: str) -> float | None:
        match = re.search(pattern, text, re.IGNORECASE)
        if not match:
            return None
        cleaned = match.group(1).replace(" ", "").replace("\u00a0", "").replace(",", ".")
        return safe_float(cleaned)

    def _parse_detail_characteristics(
        self, lines: list[str], short_lines: list[str], soup: BeautifulSoup
    ) -> dict[str, Any]:
        li_lines = [
            re.sub(r"\s+", " ", li.get_text(" ", strip=True)).strip() for li in soup.select("li")
        ]
        feature_lines = [line for line in li_lines if line] or short_lines
        text = " ".join(short_lines)
        surface = self._regex_float(" ".join(lines), r"\bSurface\s*:?\s*(\d+(?:[.,]\d+)?)\s*m")
        if surface is None:
            surface_match = _SURFACE_RE.search(text)
            surface = safe_float(surface_match.group(1)) if surface_match else None
        rooms = self._regex_int(text, r"Nombre de pièces\s*(\d+)")
        if rooms is None:
            rooms = self._regex_int(" ".join(lines), r"(\d+)\s*pièces?")
        bedrooms = self._regex_int(text, r"Nombre de chambres\s*(\d+)")
        if bedrooms is None:
            bedrooms = self._regex_int(" ".join(lines), r"(\d+)\s*chambres?")
        floor = self._regex_int(" ".join(lines), r"Etage\s*:\s*(-?\d+)")
        year = self._regex_int(
            " ".join(lines), r"Année(?: de construction)?\s*:?\s*((?:19|20)\d{2})"
        )
        bathrooms = self._regex_int(" ".join(lines), r"(\d+)\s*salles? de bains?")
        showers = self._regex_int(" ".join(lines), r"(\d+)\s*salles? d'eau")
        toilets = self._regex_int(" ".join(lines), r"(\d+)\s*WC")
        exposure_match = re.search(r"Exposition\s*:?\s*([^\n|]+)", " ".join(short_lines))
        heating_match = re.search(r"Chauffage\s*:?\s*([^\n|]+)", " ".join(short_lines))
        condition_match = re.search(r"\b(?:État|Etat)\s*:?\s*([^\n|]+)", " ".join(short_lines))
        return {
            "surface": surface,
            "land_surface": self._regex_float(
                " ".join(lines), r"Surface (?:du )?terrain\s*:?\s*(\d+(?:[.,]\d+)?)"
            ),
            "rooms": rooms,
            "bedrooms": bedrooms,
            "bathrooms": bathrooms,
            "shower_rooms": showers,
            "toilets": toilets,
            "floor": floor,
            "construction_year": year,
            "exposure": exposure_match.group(1).strip() if exposure_match else None,
            "heating": heating_match.group(1).strip() if heating_match else None,
            "condition": condition_match.group(1).strip() if condition_match else None,
            "balcony_surface": self._regex_float(
                " ".join(lines), r"Surface (?:du )?balcon\s*:?\s*(\d+(?:[.,]\d+)?)"
            ),
            "terrace_surface": self._regex_float(
                " ".join(lines), r"Surface (?:de la )?terrasse\s*:?\s*(\d+(?:[.,]\d+)?)"
            ),
            "garden_surface": self._regex_float(
                " ".join(lines), r"Surface (?:du )?jardin\s*:?\s*(\d+(?:[.,]\d+)?)"
            ),
            "parking_places": self._regex_int(
                " ".join(lines), r"(\d+)\s*(?:places? de parking|parkings?)"
            ),
            "has_elevator": self._flag(feature_lines, "ascenseur"),
            "has_balcony": self._flag(feature_lines, "balcon"),
            "has_terrace": self._flag(feature_lines, "terrasse"),
            "has_garden": self._flag(feature_lines, "jardin"),
            "has_parking": self._flag(feature_lines, "parking")
            or self._flag(feature_lines, "garage"),
            "has_garage": self._flag(feature_lines, "garage"),
            "has_cellar": self._flag(feature_lines, "cave"),
            "is_furnished": self._flag(feature_lines, "meublé"),
            "has_pool": self._flag(feature_lines, "piscine"),
            "has_air_conditioning": self._flag(feature_lines, "climatisation"),
            "is_duplex": self._flag(feature_lines, "duplex"),
            "has_fiber": self._fiber_status(lines),
        }

    @staticmethod
    def _flag(short_lines: list[str], term: str) -> bool | None:
        lowered_term = term.lower()
        for line in short_lines:
            low = line.lower()
            if lowered_term in low:
                if any(negative in low for negative in ("sans ", "non ", "pas de ", "aucun")):
                    return False
                return True
        return None

    @staticmethod
    def _fiber_status(lines: list[str]) -> bool | None:
        for index, line in enumerate(lines):
            low = line.lower()
            if "fibre" not in low:
                continue
            for follow in lines[index + 1 : index + 3]:
                if follow.isdigit():
                    return int(follow) > 0
            if any(word in low for word in ("éligible", "eligible", "déployé", "deploye")):
                return True
            if any(word in low for word in ("non éligible", "non eligible", "indisponible")):
                return False
        for line in lines:
            low = line.lower()
            if "fibre" in low and any(
                word in low for word in ("éligible", "eligible", "déployé", "deploye")
            ):
                return True
        return None

    @staticmethod
    def _parse_detail_energy(soup: BeautifulSoup, lines: list[str]) -> dict[str, Any]:
        grade = None
        ghg_grade = None
        energy_node = soup.select_one(".DPE_consEnerNote")
        if energy_node is not None:
            match = _NOTE_ENERG_RE.search(str(energy_node.get("class") or ""))
            if match:
                grade = match.group(1)
        ghg_node = soup.select_one(".DPE_effSerreNote")
        if ghg_node is not None:
            class_text = str(ghg_node.get("class") or "")
            match = re.search(r"Note(?:GES[^_]*_|Energ_)([A-G])", class_text)
            if match:
                ghg_grade = match.group(1)
        dpe_block = soup.select_one(".DPE_greyPadd")
        block_text = (
            dpe_block.get_text(" ", strip=True) if dpe_block is not None else " ".join(lines)
        )
        consumption_match = re.search(r"(\d+(?:[.,]\d+)?)\s*kWh", block_text, re.IGNORECASE)
        emission_match = re.search(r"(\d+(?:[.,]\d+)?)\s*kg\s*CO", block_text, re.IGNORECASE)
        date_match = re.search(r"Fait le\s*:\s*(\d{2}/\d{2}/\d{4})", block_text)
        dpe_date = None
        if date_match:
            parsed = parse_fr_datetime(date_match.group(1))
            dpe_date = parsed.date().isoformat() if parsed else date_match.group(1)
        return {
            "grade": grade,
            "consumption": safe_float(consumption_match.group(1).replace(",", "."))
            if consumption_match
            else None,
            "ghg_grade": ghg_grade,
            "ghg_emission": safe_float(emission_match.group(1).replace(",", "."))
            if emission_match
            else None,
            "dpe_date": dpe_date,
        }

    @staticmethod
    def _parse_detail_contact(soup: BeautifulSoup, lines: list[str]) -> dict[str, Any]:
        seller_type = None
        pro_button = soup.select_one(".fcbx_contactAnnonceur_Pro")
        has_phone_node = soup.select_one("#detail_contactvend_tel")
        has_mail_node = soup.select_one("#detail_contactvend_mail")
        if pro_button is not None or any("L'annonceur professionnel" in line for line in lines):
            seller_type = "agency"
        else:
            contact_line = next((line for line in lines if line.startswith("Contactez ")), "")
            if "particulier" in contact_line.lower() or any(
                "annonceur particulier" in line.lower() for line in lines
            ):
                seller_type = "private"
        agency_name = None
        for anchor in soup.select("a[href*='/immobilier/pro/']"):
            text = re.sub(r"\s+", " ", anchor.get_text(" ", strip=True)).strip()
            if 2 <= len(text) <= 120 and "site web" not in text.lower():
                agency_name = text
                break
        if agency_name is None:
            contact_line = next((line for line in lines if line.startswith("Contactez ")), "")
            if contact_line:
                agency_name = contact_line.removeprefix("Contactez ").split(" (")[0].strip() or None
        return {
            "agency_name": agency_name,
            "seller_type": seller_type,
            "has_phone": has_phone_node is not None,
            "has_email": has_mail_node is not None,
        }

    def _extract_raw_card(self, card: Tag, postal_code: str) -> dict[str, Any] | None:
        external_id = str(card.get("data-id") or "").strip()
        h3 = card.find("h3")
        if not external_id or h3 is None:
            return None
        h3_text = re.sub(r"\s+", " ", h3.get_text(" ", strip=True)).strip()
        price_element = card.select_one(".encoded-lnk")
        price_text = (
            re.sub(r"\s+", " ", price_element.get_text(" ", strip=True)).strip()
            if price_element is not None
            else ""
        )
        city, parsed_department = self._extract_location(h3_text, postal_code)
        rooms, bedrooms = self._extract_room_counts(card)
        energy_grade, energy_consumption = self._extract_energy(card)
        published_at = self._extract_published_date(card)
        card_attributes = {str(key): str(value) for key, value in card.attrs.items()}
        return {
            "card_id": external_id,
            "url": self._extract_url(card),
            "title": h3_text,
            "h3_text": h3_text,
            "h3_html": str(h3),
            "card_html": str(card),
            "card_text": re.sub(r"\s+", " ", card.get_text(" ", strip=True)).strip(),
            "card_attributes": card_attributes,
            "data_attributes": {
                key: value for key, value in card_attributes.items() if key.startswith("data-")
            },
            "anchors": [
                {
                    "href": str(anchor.get("href") or ""),
                    "title": str(anchor.get("title") or ""),
                    "text": re.sub(r"\s+", " ", anchor.get_text(" ", strip=True)).strip(),
                }
                for anchor in card.select("a[href]")
            ],
            "property_type": self._extract_property_type(card, h3_text).value,
            "raw_property_type": h3_text.split(" ", 1)[0] if h3_text else None,
            "price_text": price_text,
            "price": self._extract_price(card),
            "surface": self._extract_surface(h3_text, card),
            "city": city,
            "parsed_department": parsed_department,
            "search_postal_code": postal_code,
            "department": extract_department(postal_code),
            "rooms": rooms,
            "bedrooms": bedrooms,
            "energy_grade": energy_grade.value,
            "energy_consumption": energy_consumption,
            "published_at": published_at.isoformat() if published_at else None,
            "contact_type": self._resolve_contact_type(card).value,
            "description": self._extract_description(card),
            "images": self._extract_images(card),
        }

    def _build_entity(self, payload: dict[str, Any]) -> PropertyEntity | None:
        external_id = str(payload.get("card_id") or "").strip()
        if not external_id:
            return None
        property_type = PropertyType.from_string(self._optional_str(payload.get("property_type")))
        if property_type not in SUPPORTED_TYPES:
            return None
        url = self._optional_str(payload.get("url"))
        if not url:
            return None
        price = safe_float(payload.get("price"))
        surface = safe_float(payload.get("surface"))
        if price is None or price <= 0 or surface is None or surface <= 0:
            return None
        postal_code = standardize_postal_code(self._optional_str(payload.get("search_postal_code")))
        department = extract_department(postal_code)
        parsed_department = self._optional_str(payload.get("parsed_department"))
        if parsed_department and department and parsed_department != department:
            return None
        h3_text = str(payload.get("h3_text") or payload.get("title") or "")
        title = _SURFACE_RE.sub(lambda m: f"{m.group(1)} m²", h3_text, count=1)
        description = str(payload.get("description") or "")
        text = f"{title} {description}"
        has_reno = detect_renovation_potential(text)
        coprop = extract_coprop_details(description)
        lower = text.lower()
        images = [str(image) for image in payload.get("images") or [] if image]
        return PropertyEntity(
            id=f"paruvendu-{external_id}",
            source="paruvendu",
            external_id=external_id,
            title=title,
            property_type=property_type,
            price=Price(price),
            surface=SurfaceArea(surface),
            city=str(payload.get("city") or "France"),
            postal_code=postal_code,
            department=department,
            district=extract_district(postal_code),
            url=url,
            rooms=safe_int(payload.get("rooms")),
            bedrooms=safe_int(payload.get("bedrooms")),
            contact_type=ContactType.from_string(self._optional_str(payload.get("contact_type"))),
            building_condition=self._resolve_condition(text),
            raw_property_type=self._optional_str(payload.get("raw_property_type")),
            energy_grade=EnergyGrade.from_string(self._optional_str(payload.get("energy_grade"))),
            energy_consumption=safe_float(payload.get("energy_consumption")),
            description=description,
            images=images,
            features=extract_features(description=description, has_renovation=has_reno),
            has_renovation_potential=has_reno,
            is_entire_building=property_type == PropertyType.BUILDING or "immeuble" in lower,
            is_subdividable=any(word in lower for word in ("division", "divisible", "plateau")),
            keywords_detected=detect_investment_keywords(text),
            is_coprop=coprop.get("is_coprop"),
            coprop_lots_count=coprop.get("coprop_lots_count"),
            coprop_annual_charges=coprop.get("coprop_annual_charges"),
            coprop_has_procedure=coprop.get("coprop_has_procedure"),
            published_at=self._parse_iso_datetime(payload.get("published_at")),
            extra_attributes={"card_id": external_id},
            investment=self._summary_profile(payload, description, has_reno),
        )

    @staticmethod
    def _optional_str(value: Any) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    @staticmethod
    def _parse_iso_datetime(value: Any) -> datetime | None:
        if not isinstance(value, str) or not value:
            return None
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None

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
