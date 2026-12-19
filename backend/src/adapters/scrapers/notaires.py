"""Notaires (immobilier.notaires.fr) scraper adapter implementing ListingSourcePort."""

import re
from dataclasses import replace
from datetime import UTC, datetime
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
    standardize_city,
    standardize_postal_code,
)
from backend.src.core.entities.investment import InvestmentProfile, PriceHistoryEntry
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

NOTAIRES_BASE_URL = "https://www.immobilier.notaires.fr"
NOTAIRES_SUGGEST_URL = f"{NOTAIRES_BASE_URL}/pub-services/geo-consultation/v1/localites/suggestion"
NOTAIRES_SEARCH_URL = f"{NOTAIRES_BASE_URL}/pub-services/inotr-www-annonces/v1/annonces"
NOTAIRES_DETAIL_URL = f"{NOTAIRES_BASE_URL}/pub-services/inotr-www-annonces/v1/annonces"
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

    source_name = "notaires"
    detail_delay_seconds = 10.0

    def __init__(self, timeout: float = 15.0) -> None:
        self._timeout = timeout

    async def fetch_raw_listings(self, scan_filter: ScanFilter) -> list[RawListing]:
        """Fetch complete notaires sale rows, preserving every field returned by the API."""
        criteria = scan_filter if isinstance(scan_filter, ScanFilter) else ScanFilter()
        query = first_postal_code(criteria.postal_codes) or criteria.city
        if not query:
            return []
        try:
            async with httpx.AsyncClient(headers=DEFAULT_HEADERS, timeout=self._timeout) as client:
                localite_ids = await self._resolve_localites(client, criteria, query)
                if not localite_ids:
                    return []
                return await self._fetch_raw_annonces(client, criteria, localite_ids)
        except ScrapingError:
            raise
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise ScrapingError(f"Notaires fetch failed: {exc}") from exc

    async def fetch_listings(self, scan_filter: ScanFilter) -> list[PropertyEntity]:
        """Fetch and normalize live notaires listings, never fabricating properties."""
        criteria = scan_filter if isinstance(scan_filter, ScanFilter) else ScanFilter()
        listings: list[PropertyEntity] = []
        for raw in await self.fetch_raw_listings(criteria):
            prop = self.map_raw_listing(raw)
            if prop is None:
                continue
            if not criteria.matches_postal_code(prop.postal_code):
                continue
            if not self._matches_criteria(prop, criteria):
                continue
            listings.append(prop)
        return listings

    def map_raw_listing(self, raw: RawListing) -> PropertyEntity | None:
        """Normalize one stored notaires row into a domain entity."""
        if raw.source != "notaires":
            return None
        row = raw.payload.get("row")
        if not isinstance(row, dict):
            return None
        return self._map_row(row)

    async def fetch_detail(self, raw: RawListing) -> RawListing:
        """Fetch the complete Notaires annonce JSON for one summary row."""
        if raw.source != "notaires":
            raise ScrapingError(f"Notaires adapter cannot enrich source {raw.source}")
        try:
            async with httpx.AsyncClient(headers=DEFAULT_HEADERS, timeout=self._timeout) as client:
                response = await client.get(f"{NOTAIRES_DETAIL_URL}/{raw.external_id}")
        except httpx.HTTPError as exc:
            raise ScrapingError(f"Notaires detail fetch failed: {exc}") from exc
        if is_blocked_response(response.status_code, response.text):
            raise PortalBlockedError(
                f"Notaires detail blocked (HTTP {response.status_code}) for {raw.external_id}"
            )
        if response.status_code != 200:
            raise ScrapingError(
                f"Notaires detail returned HTTP {response.status_code} for {raw.external_id}"
            )
        try:
            payload = response.json()
        except ValueError as exc:
            raise ScrapingError(f"Notaires detail returned invalid JSON: {exc}") from exc
        if not isinstance(payload, dict):
            raise ScrapingError("Notaires detail returned an unexpected payload shape")
        return raw.with_detail(payload)

    def apply_detail(self, raw: RawListing, entity: PropertyEntity) -> PropertyEntity:
        """Merge complete Notaires detail JSON into the entity investment profile."""
        if raw.source != "notaires" or not isinstance(raw.detail_payload, dict):
            return entity
        detail = raw.detail_payload
        profile = self._detail_profile(detail, entity)
        if raw.detail_fetched_at is not None:
            profile = replace(profile, detail_fetched_at=raw.detail_fetched_at)
        profile = merge_profiles(entity.investment, profile)
        description = self._detail_description(detail) or entity.description
        images = self._detail_images(detail)
        has_reno = detect_renovation_potential(description) or bool(profile.work_to_do)
        features = self._detail_features(detail, description, profile, has_reno)
        enriched = merge_profile_into_entity(
            entity,
            profile,
            description=description or None,
            images=images or None,
            features=features,
        )
        return replace(enriched, has_renovation_potential=True) if has_reno else enriched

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

    async def _fetch_raw_annonces(
        self, client: httpx.AsyncClient, criteria: ScanFilter, localite_ids: list[str]
    ) -> list[RawListing]:
        type_codes = self._resolve_type_codes(criteria)
        if not type_codes:
            return []
        collected: list[RawListing] = []
        seen: set[str] = set()
        mapped_count = 0
        page = 1
        while mapped_count < criteria.limit:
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
            nb_pages = safe_int(data.get("nbPages"))
            nb_total = safe_int(data.get("nbTotalAnnonces"))
            for row in raw_rows:
                if not isinstance(row, dict):
                    continue
                external_id = str(row.get("annonceId") or row.get("id") or "").strip()
                if not external_id or external_id in seen:
                    continue
                seen.add(external_id)
                url = str(row.get("urlDetailAnnonceFr") or "").strip() or None
                collected.append(
                    RawListing(
                        source="notaires",
                        external_id=external_id,
                        url=url,
                        payload={
                            "row": row,
                            "search": {
                                "localites": localite_ids,
                                "typeBiens": type_codes,
                                "typeTransactions": "VENTE",
                                "page": page,
                                "parPage": PAGE_SIZE,
                                "nbPages": nb_pages,
                                "nbTotalAnnonces": nb_total,
                            },
                        },
                    )
                )
                prop = self._map_row(row)
                if (
                    prop is not None
                    and criteria.matches_postal_code(prop.postal_code)
                    and self._matches_criteria(prop, criteria)
                ):
                    mapped_count += 1
                if mapped_count >= criteria.limit:
                    break
            total_pages = nb_pages or 1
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
            investment=self._summary_profile(row, description, has_reno),
        )

    def _summary_profile(
        self, row: dict[str, Any], description: str, has_reno: bool
    ) -> InvestmentProfile:
        coprop = extract_coprop_details(description)
        variation = self._optional_text(row.get("variation"))
        is_new = str(row.get("ancienNeuf") or "").upper() == "NEUF"
        return InvestmentProfile(
            reference=self._optional_text(row.get("reference")),
            is_exclusive=safe_bool(row.get("exclusivite")),
            notary_fees=safe_float(row.get("emoluments")),
            notary_fees_payer=self._normalize_payer(row.get("redevableEmoluments")),
            property_tax_annual=safe_float(row.get("taxeFonciere")),
            price_reduced=(variation.upper() == "BAISSE") if variation else None,
            is_coprop=coprop.get("is_coprop"),
            coprop_lots_count=coprop.get("coprop_lots_count"),
            coprop_annual_charges=coprop.get("coprop_annual_charges"),
            coprop_has_procedure=coprop.get("coprop_has_procedure"),
            land_surface=(
                safe_float(row.get("surfaceTerrain"))
                if (safe_float(row.get("surfaceTerrain")) or 0) > 0
                else None
            ),
            rooms=self._positive_int(row.get("nbPieces")),
            bedrooms=self._positive_int(row.get("nbChambres")),
            building_condition=BuildingCondition.NEW if is_new else BuildingCondition.UNKNOWN,
            work_to_do=True if has_reno else None,
            proximity=tuple(extract_proximity(description)),
            seller_type="notaire",
        )

    def _detail_profile(self, detail: dict[str, Any], entity: PropertyEntity) -> InvestmentProfile:
        vente_raw = detail.get("vente")
        bien_raw = detail.get("bien")
        contact_raw = detail.get("contact")
        vente: dict[str, Any] = vente_raw if isinstance(vente_raw, dict) else {}
        bien: dict[str, Any] = bien_raw if isinstance(bien_raw, dict) else {}
        contact: dict[str, Any] = contact_raw if isinstance(contact_raw, dict) else {}
        sub = self._property_subobject(bien)
        copro = self._coprop_object(bien, sub, detail)
        description = self._detail_description(detail) or entity.description
        coprop_text = extract_coprop_details(description)
        history = self._price_history(vente)
        price_reduced: bool | None = None
        if history:
            price_reduced = any((entry.variation or "").upper() == "BAISSE" for entry in history)
        elif entity.investment.price_reduced is not None:
            price_reduced = entity.investment.price_reduced

        copro_lots = self._first_int(copro, ("nbLots", "nombreLots", "lots")) or (
            coprop_text.get("coprop_lots_count")
        )
        procedure = self._first_bool(copro, ("procedure", "procedureEnCours", "hasProcedure"))
        if procedure is None:
            procedure = coprop_text.get("coprop_has_procedure")
        if copro_lots is not None and copro:
            is_coprop: bool | None = True
        else:
            is_coprop = True if copro else coprop_text.get("is_coprop")

        energy_grade = EnergyGrade.from_string(
            self._first_str(sub, ("consommationClasse", "classeEnergie", "dpeClasse"))
        )
        ghg_grade = GHGGrade.from_string(
            self._first_str(sub, ("emissionGesClasse", "classeGes", "gesClasse"))
        )
        etat = self._first_str(sub, ("etat",))
        condition = BuildingCondition.from_string(etat)
        if (
            condition is BuildingCondition.UNKNOWN
            and str(self._first_str(sub, ("ancienNeuf",)) or "").upper() == "NEUF"
        ):
            condition = BuildingCondition.NEW
        has_reno = detect_renovation_potential(description) or bool(
            etat and ("renov" in etat.lower() or "travail" in etat.lower())
        )
        work_to_do: bool | None
        if has_reno:
            work_to_do = True
        elif condition in (BuildingCondition.NEW, BuildingCondition.GOOD):
            work_to_do = False
        else:
            work_to_do = None

        parking_places = self._first_int(sub, ("nbStationnements", "nbParkings"))
        has_parking = (
            True
            if (parking_places or 0) > 0
            else self._first_bool(sub, ("stationnement", "parking", "garage", "box", "boxFerme"))
        )
        has_garage = self._first_bool(sub, ("garage", "box", "boxFerme"))
        if has_garage is None and self._first_int(sub, ("nbGarages",)):
            has_garage = True
        proximity = self._detail_proximity(sub, description)
        contact_name = self._first_str(contact, ("raisonSociale", "nom", "nomOffice"))
        contact_city = self._first_str(contact, ("ville",))
        email = self._first_str(contact, ("mail", "email"))
        phone = self._first_str(contact, ("telephone", "phone"))
        syndic = self._first_str(copro, ("coordonneesSyndic", "syndic", "nomSyndic"))
        charges = self._first_float(copro, ("chargesAnnuelles", "montantCharges", "charges"))
        if charges is None:
            charges = self._first_float(sub, ("chargesAnnuelles", "montantCharges"))
        if charges is None:
            charges = coprop_text.get("coprop_annual_charges")
        return InvestmentProfile(
            detail_fetched_at=entity.investment.detail_fetched_at,
            detail_url=self._optional_text(vente.get("urlDetailAnnonceFr")) or entity.url,
            reference=self._optional_text(vente.get("reference")) or entity.investment.reference,
            is_exclusive=safe_bool(vente.get("exclusivite")),
            notary_fees=safe_float(vente.get("emoluments")),
            notary_fees_payer=self._normalize_payer(vente.get("redevableEmoluments")),
            charges_monthly=round(charges / 12, 2) if charges is not None else None,
            coprop_annual_charges=charges,
            property_tax_annual=safe_float(sub.get("taxeFonciere")),
            price_reduced=price_reduced,
            price_history=tuple(history),
            is_coprop=is_coprop,
            coprop_lots_count=copro_lots,
            coprop_has_procedure=procedure,
            coprop_syndic_name=syndic,
            energy_grade=energy_grade,
            energy_consumption=safe_float(sub.get("consommation")),
            ghg_grade=ghg_grade,
            ghg_emission=safe_float(sub.get("emissionGes")),
            dpe_date=self._optional_text(sub.get("dateRealisationDpe")),
            energy_cost_annual_min=safe_float(sub.get("depensesEnergieMin")),
            energy_cost_annual_max=safe_float(sub.get("depensesEnergieMax")),
            energy_cost_reference_year=safe_int(sub.get("depensesEnergieAnnee")),
            heating_type=HeatingType.from_string(
                self._first_str(sub, ("chauffage", "typeChauffage"))
            ),
            work_to_do=work_to_do,
            carrez_surface=safe_float(sub.get("surfaceCarrez")),
            land_surface=(
                safe_float(sub.get("surfaceTerrain"))
                if (safe_float(sub.get("surfaceTerrain")) or 0) > 0
                else None
            ),
            rooms=self._positive_int(sub.get("nbPieces")),
            bedrooms=self._positive_int(sub.get("nbChambres")),
            bathrooms=self._positive_int(sub.get("nbSdb")),
            shower_rooms=self._positive_int(sub.get("nbSde"))
            or self._positive_int(sub.get("nbSalleEau")),
            toilets=self._positive_int(sub.get("nbWc"))
            or self._positive_int(sub.get("nbToilettes")),
            floor=safe_int(sub.get("etage")),
            total_floors=safe_int(sub.get("nbEtages")) or safe_int(sub.get("nbNiveaux")),
            construction_year=self._extract_year(
                sub.get("livraisonAnnee") or sub.get("epoqueConstruction")
            ),
            building_condition=condition,
            exposure=self._first_str(sub, ("exposition",)),
            has_elevator=self._first_bool(sub, ("ascenseur",)),
            has_balcony=self._first_bool(sub, ("balcon",)),
            balcony_surface=safe_float(sub.get("surfaceBalcon")),
            has_terrace=self._first_bool(sub, ("terrasse",)),
            terrace_surface=safe_float(sub.get("surfaceTerrasse")),
            has_garden=self._first_bool(sub, ("jardin",)),
            garden_surface=safe_float(sub.get("surfaceJardin")),
            has_parking=has_parking,
            parking_places=parking_places,
            has_garage=has_garage,
            has_cellar=self._first_bool(sub, ("cave",)),
            is_furnished=self._first_bool(sub, ("meuble", "meuble_")),
            has_pool=self._first_bool(sub, ("piscine",)),
            has_air_conditioning=self._first_bool(sub, ("climatisation",)),
            has_fiber=self._first_bool(sub, ("fibre", "fibreOptique")),
            has_georisques_mention=self._first_bool(sub, ("georisques",)),
            proximity=proximity,
            agency_name=contact_name,
            agency_city=contact_city,
            seller_type="notaire",
            has_contact_email=bool(email) if email else None,
            has_contact_phone=bool(phone) if phone else None,
        )

    @staticmethod
    def _property_subobject(bien: dict[str, Any]) -> dict[str, Any]:
        for key, value in bien.items():
            if key == "copropriete" or not isinstance(value, dict):
                continue
            if any(
                field in value
                for field in (
                    "surfaceHabitable",
                    "surfaceCarrez",
                    "nbPieces",
                    "nbChambres",
                    "consommationClasse",
                    "typeBien",
                )
            ):
                return value
        return {}

    @staticmethod
    def _coprop_object(
        bien: dict[str, Any], sub: dict[str, Any], detail: dict[str, Any]
    ) -> dict[str, Any]:
        for candidate in (
            bien.get("copropriete"),
            sub.get("copropriete"),
            detail.get("copropriete"),
        ):
            if isinstance(candidate, dict) and candidate:
                return candidate
        return {}

    @staticmethod
    def _price_history(vente: dict[str, Any]) -> list[PriceHistoryEntry]:
        entries: list[PriceHistoryEntry] = []
        for raw_entry in vente.get("historiques") or []:
            if not isinstance(raw_entry, dict):
                continue
            price = safe_float(raw_entry.get("prix"))
            if price is None or price <= 0:
                continue
            entries.append(
                PriceHistoryEntry(
                    price=price,
                    date=NotairesAdapter._parse_history_date(
                        raw_entry.get("date") or raw_entry.get("datePrix")
                    ),
                    variation=NotairesAdapter._optional_text(raw_entry.get("variation")),
                    delta_amount=safe_float(raw_entry.get("deltaPrix")),
                    delta_percentage=safe_float(raw_entry.get("pourcentage")),
                )
            )
        return entries

    @staticmethod
    def _parse_history_date(value: Any) -> datetime | None:
        if isinstance(value, (int, float)):
            timestamp = float(value)
            if timestamp > 10_000_000_000:
                timestamp /= 1000.0
            try:
                return datetime.fromtimestamp(timestamp, tz=UTC)
            except (OverflowError, OSError, ValueError):
                return None
        if isinstance(value, str) and value.strip():
            text = value.strip()
            if text.isdigit():
                return NotairesAdapter._parse_history_date(int(text))
            try:
                return datetime.fromisoformat(text.replace("Z", "+00:00"))
            except ValueError:
                return None
        return None

    @staticmethod
    def _detail_description(detail: dict[str, Any]) -> str:
        vente_raw = detail.get("vente")
        vente: dict[str, Any] = vente_raw if isinstance(vente_raw, dict) else {}
        descriptions = vente.get("descriptions")
        if not isinstance(descriptions, list):
            return ""
        candidates: list[str] = []
        for item in descriptions:
            if not isinstance(item, dict):
                continue
            for key in ("descLongue", "descCourte"):
                cleaned = clean_html_text(NotairesAdapter._optional_text(item.get(key)))
                if cleaned:
                    candidates.append(cleaned)
        return max(candidates, key=len, default="")

    @staticmethod
    def _detail_images(detail: dict[str, Any]) -> list[str]:
        vente_raw = detail.get("vente")
        vente: dict[str, Any] = vente_raw if isinstance(vente_raw, dict) else {}
        images: list[str] = []
        for media in vente.get("multimedias") or []:
            if not isinstance(media, dict):
                continue
            url: str | None = None
            for size in ("xga", "vga", "qvga", "qqvga"):
                variant = media.get(size)
                if isinstance(variant, dict) and isinstance(variant.get("url"), str):
                    candidate = variant["url"].strip()
                    if candidate:
                        url = candidate
                        break
            if url is None and isinstance(media.get("url"), str):
                url = media["url"].strip() or None
            if url and url not in images:
                images.append(url)
        return images

    @staticmethod
    def _detail_features(
        detail: dict[str, Any],
        description: str,
        profile: InvestmentProfile,
        has_reno: bool,
    ) -> list[str]:
        bien_raw = detail.get("bien")
        bien: dict[str, Any] = bien_raw if isinstance(bien_raw, dict) else {}
        sub = NotairesAdapter._property_subobject(bien)
        features = extract_features(
            description=description,
            has_elevator=profile.has_elevator,
            has_balcony=profile.has_balcony,
            has_terrace=profile.has_terrace,
            has_garden=profile.has_garden,
            has_parking=profile.has_parking,
            has_cellar=profile.has_cellar,
            has_renovation=has_reno,
            is_furnished=profile.is_furnished,
        )
        extras = {
            "pool": ("piscine",),
            "air_conditioning": ("climatisation",),
            "fireplace": ("cheminee",),
            "open_view": ("belleVue",),
            "calm": ("calme",),
            "seaside": ("bordMer",),
            "accessible": ("accesHandicapes",),
            "fiber": ("fibre", "fibreOptique"),
        }
        for tag, keys in extras.items():
            if any(safe_bool(sub.get(key)) is True for key in keys):
                features.append(tag)
        return sorted(set(features))

    @staticmethod
    def _detail_proximity(sub: dict[str, Any], description: str) -> tuple[str, ...]:
        tokens = set(extract_proximity(description))
        flags = {
            "metro": "checkMetro",
            "tram": "checkTram",
            "bus": "checkBus",
            "train": "checkGare",
            "school": "checkEcole",
            "shop": "checkCommerce",
        }
        for token, key in flags.items():
            if safe_bool(sub.get(key)) is True:
                tokens.add(token)
        return tuple(sorted(tokens))

    @staticmethod
    def _normalize_payer(value: Any) -> str | None:
        text = str(value or "").strip().lower()
        if text in {"acquereur", "acquéreur", "purchaser"}:
            return "purchaser"
        if text in {"vendeur", "seller"}:
            return "seller"
        return text or None

    @staticmethod
    def _positive_int(value: Any) -> int | None:
        parsed = safe_int(value)
        return parsed if parsed is not None and parsed > 0 else None

    @staticmethod
    def _extract_year(value: Any) -> int | None:
        if value is None:
            return None
        match = re.search(r"(19|20)\d{2}", str(value))
        return int(match.group(0)) if match else None

    @staticmethod
    def _first_str(data: dict[str, Any], keys: tuple[str, ...]) -> str | None:
        for key in keys:
            value = data.get(key)
            if value is None:
                continue
            if isinstance(value, dict):
                for nested in ("nom", "libelle", "url", "name"):
                    nested_val = value.get(nested)
                    if isinstance(nested_val, str) and nested_val.strip():
                        return NotairesAdapter._optional_text(nested_val)
                continue
            text = NotairesAdapter._optional_text(value)
            if text:
                return text
        return None

    @staticmethod
    def _first_int(data: dict[str, Any], keys: tuple[str, ...]) -> int | None:
        for key in keys:
            if key in data:
                parsed = safe_int(data.get(key))
                if parsed is not None:
                    return parsed
        return None

    @staticmethod
    def _first_float(data: dict[str, Any], keys: tuple[str, ...]) -> float | None:
        for key in keys:
            if key in data:
                parsed = safe_float(data.get(key))
                if parsed is not None:
                    return parsed
        return None

    @staticmethod
    def _first_bool(data: dict[str, Any], keys: tuple[str, ...]) -> bool | None:
        for key in keys:
            if key in data:
                parsed = safe_bool(data.get(key))
                if parsed is not None:
                    return parsed
        return None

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
