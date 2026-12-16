import pytest

from backend.src.adapters.scrapers.seloger import SeLogerAdapter
from backend.src.core.entities.value_objects import ContactType, EnergyGrade, PropertyType

SAMPLE_SELOGER_RESPONSE = {
    "items": [
        {
            "id": "sl-9988",
            "title": "Charmant 2 pièces Bordeaux",
            "estateType": "appartement",
            "pricing": {"rawPrice": 220000},
            "surface": 44.0,
            "rooms": 2,
            "bedrooms": 1,
            "bathrooms": 1,
            "floor": 1,
            "hasElevator": False,
            "hasBalcony": True,
            "hasCellar": True,
            "charges": 70,
            "propertyTax": 580,
            "city": "Bordeaux",
            "postalCode": "33000",
            "dpe": {
                "energyGrade": "D",
                "energyValue": 195.0,
                "ghgGrade": "D",
                "ghgValue": 25.0,
            },
            "description": "Appartement avec travaux de rénovation, belle rentabilité possible.",
            "photos": ["https://photos.seloger.com/9988.jpg"],
            "coordinates": {"latitude": 44.8378, "longitude": -0.5792},
        },
        {
            "id": "sl-7766",
            "title": "Maison avec jardin",
            "estateType": "maison",
            "pricing": {"rawPrice": 390000},
            "surface": 120.0,
            "rooms": 5,
            "bedrooms": 4,
            "hasGarden": True,
            "hasParking": True,
            "city": "Nantes",
            "postalCode": "44000",
            "description": "Belle maison familiale.",
            "photos": [],
        },
    ]
}


@pytest.mark.asyncio
async def test_seloger_parse_raw_ads():
    adapter = SeLogerAdapter()
    properties = adapter.parse_ads(SAMPLE_SELOGER_RESPONSE["items"])

    assert len(properties) == 2

    p1 = properties[0]
    assert p1.external_id == "sl-9988"
    assert p1.source == "seloger"
    assert p1.price.amount == 220000.0
    assert p1.surface.square_meters == 44.0
    assert p1.property_type == PropertyType.APARTMENT
    assert p1.contact_type == ContactType.AGENCY
    assert p1.rooms == 2
    assert p1.bedrooms == 1
    assert p1.floor == 1
    assert p1.has_elevator is False
    assert p1.has_balcony is True
    assert p1.has_cellar is True
    assert p1.charges_monthly == 70.0
    assert p1.property_tax_annual == 580.0
    assert p1.energy_grade == EnergyGrade.D
    assert p1.energy_consumption == 195.0
    assert p1.ghg_grade == "D"
    assert p1.ghg_emission == 25.0
    assert p1.department == "33"
    assert p1.has_renovation_potential is True
    assert "balcony" in p1.features
    assert "cellar" in p1.features
    assert p1.url == "https://www.seloger.com/annonces/achat/sl-9988.htm"

    p2 = properties[1]
    assert p2.external_id == "sl-7766"
    assert p2.property_type == PropertyType.HOUSE
    assert p2.has_garden is True
    assert p2.has_parking is True
    assert p2.department == "44"


@pytest.mark.asyncio
async def test_seloger_fallback_generation():
    from backend.src.core.use_cases.scan_listings import ScanFilter

    adapter = SeLogerAdapter()
    listings = adapter._generate_fallback_listings(
        ScanFilter(city="Lille", postal_codes=("59800",))
    )
    assert len(listings) >= 2
    for listing in listings:
        assert listing.source == "seloger"
        assert listing.postal_code == "59800"
        assert listing.department == "59"
