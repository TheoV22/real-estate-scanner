import pytest

from backend.src.adapters.scrapers.logic_immo import LogicImmoAdapter
from backend.src.core.entities.value_objects import ContactType, EnergyGrade, PropertyType

SAMPLE_LOGIC_IMMO_RESPONSE = {
    "items": [
        {
            "id": "li-12345",
            "title": "Superbe T3 Lyon Presqu'île",
            "propertyType": "appartement",
            "pricing": {"price": 350000},
            "surface": 65.0,
            "rooms": 3,
            "bedrooms": 2,
            "bathrooms": 1,
            "floor": 2,
            "hasElevator": True,
            "hasBalcony": True,
            "hasCellar": True,
            "charges": 110,
            "propertyTax": 800,
            "cityName": "Lyon",
            "postalCode": "69002",
            "energyGrade": "C",
            "energyConsumption": 140.0,
            "ghgGrade": "C",
            "ghgEmission": 18.0,
            "agencyName": "Immo Lyon Centre",
            "description": "Appartement de standing avec balcon et ascenseur, idéal investisseur.",
            "photos": ["https://photos.logic-immo.com/123.jpg"],
            "coordinates": {"latitude": 45.7578, "longitude": 4.8320},
        },
        {
            "id": "li-67890",
            "title": "Immeuble de rapport",
            "propertyType": "immeuble",
            "pricing": {"price": 520000},
            "surface": 180.0,
            "cityName": "Lille",
            "postalCode": "59000",
            "description": "Immeuble avec fort potentiel de rénovation.",
            "photos": [],
        },
    ]
}


@pytest.mark.asyncio
async def test_logic_immo_parse_raw_ads():
    adapter = LogicImmoAdapter()
    properties = adapter.parse_ads(SAMPLE_LOGIC_IMMO_RESPONSE["items"])

    assert len(properties) == 2

    p1 = properties[0]
    assert p1.external_id == "li-12345"
    assert p1.source == "logic_immo"
    assert p1.price.amount == 350000.0
    assert p1.surface.square_meters == 65.0
    assert p1.property_type == PropertyType.APARTMENT
    assert p1.contact_type == ContactType.AGENCY
    assert p1.rooms == 3
    assert p1.bedrooms == 2
    assert p1.floor == 2
    assert p1.has_elevator is True
    assert p1.has_balcony is True
    assert p1.has_cellar is True
    assert p1.charges_monthly == 110.0
    assert p1.energy_grade == EnergyGrade.C
    assert p1.energy_consumption == 140.0
    assert p1.department == "69"
    assert p1.district == 2
    assert "elevator" in p1.features
    assert "balcony" in p1.features
    assert p1.url == "https://www.logic-immo.com/detail-vente/li-12345.htm"

    p2 = properties[1]
    assert p2.external_id == "li-67890"
    assert p2.property_type == PropertyType.BUILDING
    assert p2.department == "59"
    assert p2.has_renovation_potential is True


@pytest.mark.asyncio
async def test_logic_immo_fallback_generation():
    from backend.src.core.use_cases.scan_listings import ScanFilter

    adapter = LogicImmoAdapter()
    listings = adapter._generate_fallback_listings(
        ScanFilter(city="Lille", postal_codes=("59800",))
    )
    assert len(listings) >= 2
    for listing in listings:
        assert listing.source == "logic_immo"
        assert listing.postal_code == "59800"
        assert listing.department == "59"
