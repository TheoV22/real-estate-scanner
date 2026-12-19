import httpx
import pytest

from backend.src.adapters.scrapers.notaires import NotairesAdapter
from backend.src.core.entities.raw_listing import RawListing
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


def test_notaires_map_raw_listing_preserves_complete_row_payload():
    adapter = NotairesAdapter()
    raw = RawListing(
        source="notaires",
        external_id="2108094",
        payload={"row": APP_ROW, "search": {"localites": ["25154"], "page": 1}},
    )

    prop = adapter.map_raw_listing(raw)

    assert prop is not None
    assert prop.external_id == "2108094"
    assert raw.payload["row"]["emoluments"] == 9000
    assert raw.payload["row"]["redevableEmoluments"] == "ACQUEREUR"
    assert raw.payload["search"]["localites"] == ["25154"]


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
async def test_notaires_fetch_raw_listings_preserves_rows_and_search_metadata(monkeypatch):
    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None, **kwargs):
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

    raw_listings = await adapter.fetch_raw_listings(ScanFilter(postal_codes=("59000",), limit=10))

    assert {raw.external_id for raw in raw_listings} == {"2108094", "9999", "10000"}
    first = next(raw for raw in raw_listings if raw.external_id == "2108094")
    assert first.payload["row"]["reference"] == "59007-1967"
    assert first.payload["search"]["localites"] == ["25154"]
    assert first.payload["search"]["typeBiens"] == ["APP", "MAI", "IMM"]
    assert first.url == APP_ROW["urlDetailAnnonceFr"]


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


DETAIL_JSON = {
    "id": 2108094,
    "status": "LIGNE",
    "vente": {
        "reference": "REF-DETAIL",
        "emoluments": 9000,
        "redevableEmoluments": "ACQUEREUR",
        "exclusivite": "OUI",
        "prixTotal": 214000,
        "descriptions": [
            {
                "descLongue": (
                    "<p>Appartement rénové au 1er étage avec balcon, cave et parking. "
                    "Proche métro, bus et commerces, fibre disponible.</p>"
                )
            }
        ],
        "multimedias": [
            {"xga": {"url": "https://media.immobilier.notaires.fr/inotr/media/big1.jpg"}},
            {"url": "https://media.immobilier.notaires.fr/inotr/media/photo2.jpg"},
        ],
        "historiques": [
            {
                "prix": 214000,
                "date": "2026-10-01T00:00:00Z",
                "variation": "BAISSE",
                "deltaPrix": -6000,
                "pourcentage": -2.7,
            }
        ],
    },
    "bien": {
        "appartement": {
            "surfaceHabitable": 45.0,
            "surfaceCarrez": 43.67,
            "nbPieces": 2,
            "nbChambres": 1,
            "nbSdb": 1,
            "nbSde": 0,
            "nbWc": 1,
            "etage": 1,
            "ascenseur": "OUI",
            "balcon": "OUI",
            "terrasse": "NON",
            "cave": "OUI",
            "stationnement": "OUI",
            "nbStationnements": 1,
            "jardin": "NON",
            "piscine": "NON",
            "ancienNeuf": "ANCIEN",
            "etat": "BON",
            "chauffage": "individuel gaz",
            "exposition": "SUD",
            "consommationClasse": "E",
            "consommation": 280,
            "emissionGesClasse": "F",
            "emissionGes": 55,
            "dateRealisationDpe": "2026-01-15",
            "depensesEnergieMin": 900,
            "depensesEnergieMax": 1300,
            "depensesEnergieAnnee": 2024,
            "taxeFonciere": 950,
            "checkMetro": "OUI",
            "checkBus": "OUI",
            "checkCommerce": "OUI",
            "checkEcole": "NON",
            "fibre": "OUI",
        },
        "copropriete": {
            "nbLots": 24,
            "procedure": "NON",
            "coordonneesSyndic": "FONCIA LILLE",
            "chargesAnnuelles": 1200,
        },
    },
    "contact": {
        "raisonSociale": "ETUDE LILLE NOTAIRES",
        "ville": "Lille",
        "mail": "contact@notaire.fr",
        "telephone": "0320000000",
    },
}


def test_notaires_apply_detail_merges_price_history_energy_copro_and_contact():
    from datetime import UTC, datetime

    from backend.src.core.entities.value_objects import (
        BuildingCondition,
        EnergyGrade,
        GHGGrade,
        HeatingType,
    )

    adapter = NotairesAdapter()
    entity = adapter.parse_rows([APP_ROW])[0]
    raw = RawListing(
        source="notaires",
        external_id="2108094",
        url=APP_ROW["urlDetailAnnonceFr"],
        payload={"row": APP_ROW},
    )
    fetched_at = datetime(2026, 12, 18, 9, 0, tzinfo=UTC)
    detailed = raw.with_detail(DETAIL_JSON, fetched_at=fetched_at)

    enriched = adapter.apply_detail(detailed, entity)

    inv = enriched.investment
    assert inv.detail_fetched_at == fetched_at
    assert inv.detail_url == APP_ROW["urlDetailAnnonceFr"]
    assert inv.reference == "REF-DETAIL"
    assert inv.is_exclusive is True
    assert inv.notary_fees == 9000.0
    assert inv.notary_fees_payer == "purchaser"
    assert inv.price_reduced is True
    assert len(inv.price_history) == 1
    assert inv.price_history[0].price == 214000.0
    assert inv.price_history[0].variation == "BAISSE"
    assert inv.price_history[0].delta_amount == -6000.0
    assert inv.price_history[0].delta_percentage == -2.7
    assert inv.is_coprop is True
    assert inv.coprop_lots_count == 24
    assert inv.coprop_has_procedure is False
    assert inv.coprop_syndic_name == "FONCIA LILLE"
    assert inv.coprop_annual_charges == 1200.0
    assert inv.charges_monthly == 100.0
    assert inv.energy_grade == EnergyGrade.E
    assert inv.energy_consumption == 280.0
    assert inv.ghg_grade == GHGGrade.F
    assert inv.ghg_emission == 55.0
    assert inv.dpe_date == "2026-01-15"
    assert inv.energy_cost_annual_min == 900.0
    assert inv.energy_cost_annual_max == 1300.0
    assert inv.energy_cost_reference_year == 2024
    assert inv.heating_type == HeatingType.INDIVIDUAL_GAS
    assert inv.carrez_surface == 43.67
    assert inv.building_condition == BuildingCondition.GOOD
    assert inv.exposure == "SUD"
    assert inv.has_elevator is True
    assert inv.has_balcony is True
    assert inv.has_cellar is True
    assert inv.has_parking is True
    assert inv.parking_places == 1
    assert inv.has_fiber is True
    assert inv.agency_name == "ETUDE LILLE NOTAIRES"
    assert inv.agency_city == "Lille"
    assert inv.has_contact_email is True
    assert inv.has_contact_phone is True
    assert "metro" in inv.proximity
    assert "shop" in inv.proximity
    assert enriched.coprop_lots_count == 24
    assert enriched.charges_monthly == 100.0
    assert enriched.carrez_surface == 43.67
    assert enriched.energy_grade == EnergyGrade.E
    assert enriched.ghg_grade == GHGGrade.F
    assert enriched.images == [
        "https://media.immobilier.notaires.fr/inotr/media/big1.jpg",
        "https://media.immobilier.notaires.fr/inotr/media/photo2.jpg",
    ]
    assert enriched.description.startswith("Appartement rénové")


@pytest.mark.asyncio
async def test_notaires_fetch_detail_requests_annonce_endpoint(monkeypatch):
    calls: list[str] = []

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None, **kwargs):
            calls.append(str(url))
            return httpx.Response(200, json=DETAIL_JSON)

    monkeypatch.setattr(httpx, "AsyncClient", _FakeClient)
    adapter = NotairesAdapter()
    raw = RawListing(
        source="notaires",
        external_id="2108094",
        url=APP_ROW["urlDetailAnnonceFr"],
        payload={"row": APP_ROW},
    )

    detailed = await adapter.fetch_detail(raw)

    assert calls == [
        "https://www.immobilier.notaires.fr/pub-services/inotr-www-annonces/v1/annonces/2108094"
    ]
    assert detailed.detail_payload == DETAIL_JSON
    assert detailed.detail_fetched_at is not None
