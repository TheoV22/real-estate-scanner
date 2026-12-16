import pytest

from backend.src.adapters.scrapers.pap import PapAdapter
from backend.src.core.entities.value_objects import ContactType, EnergyGrade, GHGGrade, PropertyType

SAMPLE_PAP_RESPONSE = {
    "annonces": [
        {
            "id": "pap-777",
            "titre": "Appartement 2 pièces direct propriétaire Paris 18",
            "typebien": "appartement",
            "prix": 230000,
            "surface": 40.0,
            "nb_pieces": 2,
            "nb_chambres": 1,
            "nb_salles_de_bain": 1,
            "etage": 3,
            "ascenseur": True,
            "balcon": True,
            "cave": True,
            "charges_mensuelles": 85,
            "taxe_fonciere": 550,
            "ville": "Paris",
            "code_postal": "75018",
            "dpe_classe": "C",
            "dpe_valeur": 125.0,
            "ges_classe": "C",
            "ges_valeur": 15.0,
            "texte": (
                "Particulier vend appartement lumineux sans agence, "
                "travaux de rafraîchissement à prévoir."
            ),
            "photos": ["https://photos.pap.fr/img1.jpg"],
            "latitude": 48.8924,
            "longitude": 2.3444,
        },
        {
            "id": "pap-888",
            "titre": "Maison avec jardin",
            "typebien": "maison",
            "prix": 320000,
            "surface": 95.0,
            "nb_pieces": 4,
            "nb_chambres": 3,
            "jardin": True,
            "garage": True,
            "ville": "Marseille",
            "code_postal": "13008",
            "dpe_classe": "B",
            "texte": "Belle maison familiale au calme.",
            "photos": [],
        },
    ]
}


@pytest.mark.asyncio
async def test_pap_parse_raw_ads():
    adapter = PapAdapter()
    properties = adapter.parse_ads(SAMPLE_PAP_RESPONSE["annonces"])

    assert len(properties) == 2

    p1 = properties[0]
    assert p1.external_id == "pap-777"
    assert p1.source == "pap"
    assert p1.price.amount == 230000.0
    assert p1.surface.square_meters == 40.0
    assert p1.property_type == PropertyType.APARTMENT
    assert p1.contact_type == ContactType.PRIVATE
    assert p1.is_private_seller is True
    assert p1.agency_fees_included is False
    assert p1.agency_fee_percentage == 0.0
    assert p1.rooms == 2
    assert p1.bedrooms == 1
    assert p1.bathrooms == 1
    assert p1.floor == 3
    assert p1.has_elevator is True
    assert p1.has_balcony is True
    assert p1.has_cellar is True
    assert p1.charges_monthly == 85.0
    assert p1.property_tax_annual == 550.0
    assert p1.energy_grade == EnergyGrade.C
    assert p1.energy_consumption == 125.0
    assert p1.ghg_grade == GHGGrade.C
    assert p1.ghg_emission == 15.0
    assert p1.department == "75"
    assert p1.district == 18
    assert p1.has_renovation_potential is True
    assert "elevator" in p1.features
    assert "balcony" in p1.features
    assert "renovation_potential" in p1.features
    assert p1.url == "https://www.pap.fr/annonces/rpap-777"

    p2 = properties[1]
    assert p2.external_id == "pap-888"
    assert p2.property_type == PropertyType.HOUSE
    assert p2.is_private_seller is True
    assert p2.has_garden is True
    assert p2.has_parking is True
    assert p2.department == "13"
    assert p2.district == 8


@pytest.mark.asyncio
async def test_pap_fallback_generation():
    from backend.src.core.use_cases.scan_listings import ScanFilter

    adapter = PapAdapter()
    listings = adapter._generate_fallback_listings(
        ScanFilter(city="Lille", postal_codes=("59000",))
    )
    assert len(listings) >= 2
    for listing in listings:
        assert listing.source == "pap"
        assert listing.is_private_seller is True
        assert listing.postal_code == "59000"
        assert listing.department == "59"
