import httpx
import pytest

from backend.src.adapters.scrapers.notaires import NotairesAdapter
from backend.src.core.entities.value_objects import ContactType, PropertyType
from backend.src.core.use_cases.scan_listings import ScanFilter

SUGGESTION_RESPONSE = [
    {"type": "LOCALITE", "valeur": "27162", "label": "LILLERS (62190)"},
    {"type": "LOCALITE", "valeur": "25154", "label": "LILLE (59000)"},
]

APP_ROW = {
    "id": 2223785,
    "annonceId": 2108094,
    "dateCreation": "2026-11-19T14:36:18Z",
    "statut": "LIGNE",
    "reference": "59007-1967",
    "prixAffiche": 205000,
    "prixTotal": 214000,
    "emoluments": 9000,
    "pourcentageEmoluments": 4.4,
    "redevableEmoluments": "ACQUEREUR",
    "surface": 43.67,
    "localiteNom": "LILLE",
    "codePostal": "59000",
    "inseeCommune": "59350",
    "communeNom": "Lille",
    "quartierNom": "Centre",
    "inseeDepartement": "59",
    "regionNom": "Hauts-de-France",
    "typeTransaction": "VENTE",
    "typeBien": "APP",
    "nbPieces": 0,
    "descriptionFr": (
        "TYPE 2 LILLE CENTRE : appartement T2 situé au 1er étage, 43.67 m² loi Carrez. "
        "Copropriété de 12 lots sans procédure."
    ),
    "viager": "NON",
    "ancienNeuf": "ANCIEN",
    "urlDetailAnnonceFr": (
        "https://www.immobilier.notaires.fr/fr/annonce-immo/vente/appartement/lille-59/2108094"
    ),
    "urlPhotoPrincipale": "https://media.immobilier.notaires.fr/inotr/media/photo.jpg",
    "variation": "BAISSE",
    "nbPhoto": 11,
}

HOUSE_ROW = {
    "annonceId": 2020831,
    "dateCreation": "2026-06-26T14:23:02Z",
    "statut": "LIGNE",
    "reference": "59011-1739",
    "prixAffiche": 250000,
    "prixTotal": 260000,
    "emoluments": 10000,
    "pourcentageEmoluments": 4.0,
    "surface": 105.0,
    "surfaceTerrain": 54,
    "codePostal": "59000",
    "communeNom": "Lille",
    "quartierNom": "Lille Sud",
    "inseeCommune": "59350",
    "inseeDepartement": "59",
    "regionNom": "Hauts-de-France",
    "typeTransaction": "VENTE",
    "typeBien": "MAI",
    "nbPieces": 5,
    "nbChambres": 4,
    "descriptionFr": "Maison de ville rénovée avec jardin, division possible.",
    "viager": "NON",
    "ancienNeuf": "ANCIEN",
    "urlDetailAnnonceFr": (
        "https://www.immobilier.notaires.fr/fr/annonce-immo/vente/maison/lille-59/2020831"
    ),
    "urlPhotoPrincipale": "",
}

BUILDING_ROW = {
    "annonceId": 2083660,
    "statut": "LIGNE",
    "prixAffiche": 300000,
    "surface": 166.0,
    "codePostal": "59800",
    "communeNom": "Lille",
    "inseeDepartement": "59",
    "typeTransaction": "VENTE",
    "typeBien": "IMM",
    "nbPieces": 0,
    "descriptionFr": "Immeuble de rapport, gros potentiel investisseur.",
    "viager": "NON",
    "urlDetailAnnonceFr": (
        "https://www.immobilier.notaires.fr/fr/annonce-immo/vente/immeuble/lille-59/2083660"
    ),
}


def test_notaires_parse_rows_maps_appartement_and_extracts_rooms_from_description():
    adapter = NotairesAdapter()
    properties = adapter.parse_rows([APP_ROW])

    assert len(properties) == 1
    prop = properties[0]
    assert prop.external_id == "2108094"
    assert prop.source == "notaires"
    assert prop.property_type == PropertyType.APARTMENT
    assert prop.price.amount == 205000.0
    assert prop.surface.square_meters == 43.67
    assert prop.city == "Lille"
    assert prop.postal_code == "59000"
    assert prop.department == "59"
    assert prop.region == "Hauts-de-France"
    assert prop.neighborhood == "Centre"
    assert prop.insee_code == "59350"
    assert prop.rooms == 2
    assert prop.title == "Appartement 2 pièces à Lille (59000)"
    assert prop.contact_type == ContactType.OTHER
    assert prop.is_private_seller is False
    assert prop.is_coprop is True
    assert prop.coprop_lots_count == 12
    assert prop.coprop_has_procedure is False
    assert prop.images == ["https://media.immobilier.notaires.fr/inotr/media/photo.jpg"]
    assert prop.published_at is not None
    assert prop.extra_attributes["reference"] == "59007-1967"
    assert prop.extra_attributes["prix_total"] == 214000.0
    assert prop.extra_attributes["emoluments"] == 9000.0


def test_notaires_parse_rows_maps_house_and_building():
    adapter = NotairesAdapter()
    properties = adapter.parse_rows([HOUSE_ROW, BUILDING_ROW])

    assert [p.property_type for p in properties] == [PropertyType.HOUSE, PropertyType.BUILDING]
    house, building = properties
    assert house.rooms == 5
    assert house.bedrooms == 4
    assert house.land_surface == 54.0
    assert house.is_subdividable is True
    assert building.postal_code == "59800"
    assert building.is_entire_building is True
    assert building.has_renovation_potential is True
    assert "immeuble de rapport" in building.keywords_detected


def test_notaires_parse_rows_skips_missing_surface_and_unsupported_types():
    adapter = NotairesAdapter()
    no_surface = {**APP_ROW, "surface": 0}
    land_row = {**APP_ROW, "annonceId": 999, "typeBien": "TER"}
    viager_row = {**APP_ROW, "annonceId": 1000, "viager": "OUI"}

    assert adapter.parse_rows([no_surface, land_row, viager_row]) == []


def test_notaires_select_localite_ids_matches_postal_code_only():
    items = [
        {"valeur": "27162", "label": "LILLERS (62190)"},
        {"valeur": "25154", "label": "LILLE (59000)"},
    ]

    assert NotairesAdapter._select_localite_ids(items, ScanFilter(postal_codes=("59000",))) == [
        "25154"
    ]


@pytest.mark.asyncio
async def test_notaires_fetch_uses_localite_search_and_filters_rows(monkeypatch):
    calls: list[dict[str, object]] = []

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None, **kwargs):
            calls.append({"url": str(url), "params": params or {}})
            if "suggestion" in str(url):
                return httpx.Response(200, json=SUGGESTION_RESPONSE)
            rows = [
                APP_ROW,
                {**APP_ROW, "annonceId": 9999, "surface": 0},
                {**APP_ROW, "annonceId": 10000, "codePostal": "59800"},
            ]
            return httpx.Response(
                200,
                json={
                    "annonceResumeDto": rows,
                    "page": 1,
                    "nbPages": 1,
                    "nbTotalAnnonces": 3,
                },
            )

    monkeypatch.setattr(httpx, "AsyncClient", _FakeClient)
    adapter = NotairesAdapter()
    listings = await adapter.fetch_listings(ScanFilter(postal_codes=("59000",), limit=10))

    assert [listing.external_id for listing in listings] == ["2108094"]
    assert len(calls) == 2
    assert calls[0]["params"] == {"suggestion": "59000", "size": 10}
    search_params = calls[1]["params"]
    assert search_params["localites"] == "25154"
    assert search_params["typeBiens"] == "APP,MAI,IMM"
    assert search_params["typeTransactions"] == "VENTE"
    assert search_params["page"] == 1


@pytest.mark.asyncio
async def test_notaires_fetch_returns_no_listings_when_postal_code_not_found(monkeypatch):
    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None, **kwargs):
            return httpx.Response(200, json=[])

    monkeypatch.setattr(httpx, "AsyncClient", _FakeClient)
    adapter = NotairesAdapter()

    assert await adapter.fetch_listings(ScanFilter(postal_codes=("99999",))) == []
