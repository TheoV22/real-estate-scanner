"""Listing normalization and feature extraction helpers for scrapers."""

import re
from typing import Any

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
]


def clean_html_text(text: str | None) -> str:
    """Strip HTML tags and normalize whitespace."""
    if not text:
        return ""
    clean = re.sub(r"<[^>]+>", " ", text)
    clean = re.sub(r"\s+", " ", clean)
    return clean.strip()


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

    return sorted(list(set(features)))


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
