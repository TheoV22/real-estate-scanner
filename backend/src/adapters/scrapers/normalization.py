"""Listing normalization and feature extraction helpers for scrapers."""

import re
from dataclasses import fields, replace
from datetime import UTC, datetime
from typing import Any

from backend.src.core.entities.investment import InvestmentProfile
from backend.src.core.entities.property import PropertyEntity
from backend.src.core.entities.value_objects import (
    BuildingCondition,
    Coordinates,
    EnergyGrade,
    GHGGrade,
    HeatingType,
)
from backend.src.core.errors import DomainError

RENOVATION_KEYWORDS = [
    "à rénover",
    "a renover",
    "travaux à prévoir",
    "travaux a prevoir",
    "travaux à faire",
    "à réhabiliter",
    "rafraîchissement",
    "rafraichissement",
    "fort potentiel",
    "beau potentiel",
    "gros potentiel",
    "plateau brut",
    "plateau à aménager",
    "immeuble de rapport",
    "idéal investisseur",
    "ideal investisseur",
    "travaux nécessaires",
    "travaux de rénovation",
    "travaux de renovation",
    "rénovation à prévoir",
    "renovation a prevoir",
    "travaux",
    "rénovation",
    "renovation",
]

INVESTMENT_KEYWORDS = [
    "immeuble de rapport",
    "immeuble",
    "rentabilité",
    "rendement",
    "idéal investisseur",
    "ideal investisseur",
    "colocation",
    "déficit foncier",
    "lmnp",
    "pinel",
    "plateau",
    "division",
    "plus-value",
    "cashflow",
    "cash-flow",
]


def clean_html_text(text: str | None) -> str:
    """Strip HTML tags and normalize whitespace."""
    if not text:
        return ""
    clean = re.sub(r"<[^>]+>", " ", text)
    clean = re.sub(r"\s+", " ", clean)
    return clean.strip()


def first_postal_code(postal_codes: tuple[str, ...]) -> str | None:
    """Return the first requested postal code, or None when none was provided."""
    return postal_codes[0] if postal_codes else None


def extract_department(postal_code: str | None) -> str | None:
    """Extract 2 or 3 digit department from French postal code."""
    if not postal_code:
        return None
    code = postal_code.strip()
    if code.startswith("97"):
        return code[:3]
    if len(code) >= 2 and code[:2].isdigit():
        return code[:2]
    return None


def extract_district(postal_code: str | None) -> int | None:
    """Extract arrondissement for Paris (750xx), Lyon (6900x), Marseille (130xx)."""
    if not postal_code or len(postal_code) != 5:
        return None
    dept = postal_code[:2]
    if dept == "75" and postal_code[3:].isdigit():
        dist = int(postal_code[3:])
        return dist if 1 <= dist <= 20 else None
    if dept == "69" and postal_code.startswith("6900") and postal_code[4].isdigit():
        dist = int(postal_code[4])
        return dist if 1 <= dist <= 9 else None
    if dept == "13" and postal_code.startswith("130") and postal_code[3:].isdigit():
        dist = int(postal_code[3:])
        return dist if 1 <= dist <= 16 else None
    return None


def detect_renovation_potential(text: str) -> bool:
    """Detect if description or title mentions renovation potential or investor opportunities."""
    lower = text.lower()
    return any(kw in lower for kw in RENOVATION_KEYWORDS)


def extract_features(
    description: str,
    has_elevator: bool | None = None,
    has_balcony: bool | None = None,
    has_terrace: bool | None = None,
    has_garden: bool | None = None,
    has_parking: bool | None = None,
    has_cellar: bool | None = None,
    has_renovation: bool | None = None,
    is_furnished: bool | None = None,
) -> list[str]:
    """Compile a list of standardized amenity/characteristic tags."""
    features: list[str] = []
    desc_lower = description.lower()

    if has_elevator is True or "ascenseur" in desc_lower:
        features.append("elevator")
    if has_balcony is True or "balcon" in desc_lower:
        features.append("balcony")
    if has_terrace is True or "terrasse" in desc_lower:
        features.append("terrace")
    if has_garden is True or "jardin" in desc_lower:
        features.append("garden")
    if (
        has_parking is True
        or "parking" in desc_lower
        or "garage" in desc_lower
        or "box" in desc_lower
    ):
        features.append("parking")
    if has_cellar is True or "cave" in desc_lower or "cellier" in desc_lower:
        features.append("cellar")
    if has_renovation is True or detect_renovation_potential(description):
        features.append("renovation_potential")
    if is_furnished is True or "meublé" in desc_lower or "meuble" in desc_lower:
        features.append("furnished")

    return sorted(set(features))


def safe_bool(val: Any) -> bool | None:
    """Convert portal boolean representations (bool, OUI/NON, true/false) to bool | None."""
    if isinstance(val, bool):
        return val
    if val is None:
        return None
    text = str(val).strip().lower()
    if text in {"true", "oui", "yes", "1", "o"}:
        return True
    if text in {"false", "non", "no", "0", "n"}:
        return False
    return None


def extract_proximity(text: str) -> list[str]:
    """Detect public-transport, school and shop proximity keywords in free text."""
    lower = text.lower()
    tokens: list[str] = []
    mapping = {
        "metro": ("métro", "metro"),
        "tram": ("tramway", "tram "),
        "bus": ("bus ", "ligne de bus", "arrêt de bus", "arret de bus"),
        "train": ("gare", "train"),
        "school": ("école", "ecole", "collège", "college", "lycée", "lycee", "faculté"),
        "shop": ("commerce", "boutique", "supermarché", "supermarche", "épicerie"),
    }
    for canonical, needles in mapping.items():
        if any(needle in lower for needle in needles):
            tokens.append(canonical)
    return tokens


def is_blocked_response(status_code: int, text: str = "") -> bool:
    """Return whether an upstream response signals throttling or a captcha wall."""
    if status_code in {403, 429, 503}:
        return True
    if status_code != 200:
        return False
    lower = text.lower()
    markers = (
        "veuillez compléter le captcha",
        "veuillez completer le captcha",
        "captcha",
        "access denied",
        "too many requests",
        "trop de requêtes",
        "trafic inhabituel",
        "accès refusé",
    )
    if "<title>" in lower:
        title = lower.split("<title>", 1)[1].split("</title>", 1)[0]
        if any(marker in title for marker in markers):
            return True
    return any(marker in lower for marker in markers[2:4])


def merge_profile_into_entity(
    entity: PropertyEntity,
    profile: InvestmentProfile,
    *,
    description: str | None = None,
    images: list[str] | None = None,
    features: list[str] | None = None,
) -> PropertyEntity:
    """Merge an investment profile into the mirrored domain fields of an entity."""
    updates: dict[str, Any] = {"investment": profile}
    mirrored = (
        "charges_monthly",
        "coprop_annual_charges",
        "coprop_lots_count",
        "coprop_occupied_lots_count",
        "coprop_has_procedure",
        "property_tax_annual",
        "carrez_surface",
        "land_surface",
        "rooms",
        "bedrooms",
        "bathrooms",
        "toilets",
        "floor",
        "total_floors",
        "construction_year",
        "exposure",
        "has_elevator",
        "has_balcony",
        "has_terrace",
        "has_garden",
        "has_parking",
        "parking_places",
        "has_cellar",
        "is_furnished",
        "agency_fee_percentage",
        "is_coprop",
    )
    for name in mirrored:
        value = getattr(profile, name)
        if value is not None:
            updates[name] = value
    if profile.energy_grade is not EnergyGrade.UNKNOWN:
        updates["energy_grade"] = profile.energy_grade
    if profile.energy_consumption is not None:
        updates["energy_consumption"] = profile.energy_consumption
    if profile.ghg_grade is not GHGGrade.UNKNOWN:
        updates["ghg_grade"] = profile.ghg_grade
    if profile.ghg_emission is not None:
        updates["ghg_emission"] = profile.ghg_emission
    if profile.heating_type is not HeatingType.UNKNOWN:
        updates["heating_type"] = profile.heating_type
    if profile.building_condition is not BuildingCondition.UNKNOWN:
        updates["building_condition"] = profile.building_condition
    if profile.fees_charged_to == "purchaser":
        updates["agency_fees_included"] = True
    elif profile.fees_charged_to == "seller":
        updates["agency_fees_included"] = False
    if profile.is_address_exact is not None:
        updates["is_address_exact"] = profile.is_address_exact
    if (
        entity.coordinates is None
        and profile.latitude is not None
        and profile.longitude is not None
    ):
        try:
            updates["coordinates"] = Coordinates(
                latitude=profile.latitude, longitude=profile.longitude
            )
        except DomainError:
            pass
    if description and description.strip():
        updates["description"] = description
    if images:
        updates["images"] = images
    if features:
        updates["features"] = sorted(set(entity.features) | set(features))
    return replace(entity, **updates)


def _is_missing_profile_value(value: Any) -> bool:
    if value is None or value == ():
        return True
    return value in (
        EnergyGrade.UNKNOWN,
        GHGGrade.UNKNOWN,
        HeatingType.UNKNOWN,
        BuildingCondition.UNKNOWN,
    )


def merge_profiles(base: InvestmentProfile, fresh: InvestmentProfile) -> InvestmentProfile:
    """Overlay a freshly mapped detail profile on summary data without losing fields."""
    updates: dict[str, Any] = {}
    for field_info in fields(InvestmentProfile):
        name = field_info.name
        new_value = getattr(fresh, name)
        if _is_missing_profile_value(new_value):
            old_value = getattr(base, name)
            if not _is_missing_profile_value(old_value):
                updates[name] = old_value
    return replace(fresh, **updates)


def parse_fr_datetime(value: str | None) -> datetime | None:
    """Parse common French display dates (``DD/MM/YYYY`` or ``DD/MM/YYYY à HH:MM``)."""
    if not value:
        return None
    cleaned = re.sub(r"\s*à\s*", " ", value.strip())
    for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            return datetime.strptime(cleaned, fmt).replace(tzinfo=UTC)
        except ValueError:
            continue
    return None


def safe_float(val: Any) -> float | None:
    """Safely convert any numeric representation to float."""
    if val is None or val == "":
        return None
    try:
        if isinstance(val, str):
            cleaned = val.replace(" ", "").replace("€", "").replace(",", ".")
            return float(cleaned)
        return float(val)
    except (ValueError, TypeError):
        return None


def safe_int(val: Any) -> int | None:
    """Safely convert any numeric representation to int."""
    if val is None or val == "":
        return None
    try:
        if isinstance(val, str):
            cleaned = re.sub(r"[^\d-]", "", val)
            return int(cleaned) if cleaned else None
        return int(val)
    except (ValueError, TypeError):
        return None


def first_not_none(*values: Any) -> Any:
    """Return the first value that is not None from the given candidates.

    Unlike ``or``, this correctly handles ``False`` and ``0``.
    Example: first_not_none(ad.get("hasElevator"), ad.get("elevator"))
    """
    for v in values:
        if v is not None:
            return v
    return None


def detect_investment_keywords(text: str) -> list[str]:
    """Extract list of detected investment opportunity keywords."""
    lower = text.lower()
    return [kw for kw in INVESTMENT_KEYWORDS if kw in lower]


def standardize_city(city: str | None) -> str:
    """Clean and standardize French city names."""
    if not city:
        return "France"
    cleaned = clean_html_text(city)
    cleaned = re.sub(r"-\s*\d+.*Arrondissement.*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*\(?\d{5}\)?", "", cleaned).strip()
    return cleaned.title() if cleaned else "France"


def standardize_postal_code(postal_code: str | None) -> str:
    """Extract and standardize 5-digit French postal code."""
    if not postal_code:
        return ""
    digits = re.sub(r"[^\d]", "", postal_code)
    return digits[:5] if len(digits) >= 5 else digits


def extract_coprop_details(text: str) -> dict[str, Any]:
    """Extract co-ownership details (lots count, charges, procedure) from description text."""
    lower = text.lower()
    lots_match = re.search(r"(\d+)\s*lots", lower)
    lots_count = int(lots_match.group(1)) if lots_match else None

    charges_match = re.search(
        r"charges\s*(?:annuelles|de copropriété)?\s*(?:de|:)?\s*(\d+(?:[.,]\d+)?)\s*€", lower
    )
    annual_charges = safe_float(charges_match.group(1)) if charges_match else None

    has_proc = None
    if "pas de procédure" in lower or "aucune procédure" in lower or "sans procédure" in lower:
        has_proc = False
    elif "procédure en cours" in lower:
        has_proc = True

    is_coprop = bool(
        lots_count or annual_charges or "copropriété" in lower or "copropriete" in lower
    )
    return {
        "is_coprop": is_coprop if is_coprop else None,
        "coprop_lots_count": lots_count,
        "coprop_annual_charges": annual_charges,
        "coprop_has_procedure": has_proc,
    }
