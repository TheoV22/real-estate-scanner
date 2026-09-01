import pytest

from backend.src.adapters.scrapers.bienici import BienIciAdapter
from backend.src.core.entities.value_objects import EnergyGrade, PropertyType

SAMPLE_BIENICI_RESPONSE = {
    "realEstateAds": [
        {
            "id": "ad-bienici-101",
            "title": "Superbe T3 à rénover Paris 10ème",
            "propertyType": "flat",
            "price": 420000,
            "surfaceArea": 48.0,
            "roomsQuantity": 3,
            "bedroomsQuantity": 2,
            "bathroomsQuantity": 1,
            "floor": 3,
            "hasElevator": True,
            "hasBalcony": True,
            "hasCellar": True,
            "charges": 120,
            "propertyTax": 750,
            "city": "Paris",
            "postalCode": "75010",
            "energyClassification": "D",
            "energyValue": 210.0,
            "greenhouseGasesClassification": "B",
            "greenhouseGasesValue": 8.0,
            "contactType": "agency",
            "description": "Appartement travaux à prévoir avec charme de l ancien, parquet moulures.",
            "photos": [
                {"url": "https://photos.bienici.com/img1.jpg"},
                {"url": "https://photos.bienici.com/img2.jpg"},
            ],
            "lat": 48.8744,
            "lng": 2.3522,
        },
        {
            "id": "ad-bienici-102",
            "title": "Maison familiale avec jardin",
            "propertyType": "house",
            "price": 310000,
            "surfaceArea": 110.0,
            "roomsQuantity": 5,
            "bedroomsQuantity": 3,
            "hasGarden": True,
            "parkingPlacesQuantity": 2,
            "city": "Lyon",
            "postalCode": "69008",
            "energyClassification": "B",
            "description": "Belle maison au calme.",
            "photos": [],
            "lat": 45.7485,
            "lng": 4.8467,
        },
    ]
}


@pytest.mark.asyncio
async def test_bienici_parse_raw_ads():
    adapter = BienIciAdapter()
    properties = adapter.parse_ads(SAMPLE_BIENICI_RESPONSE["realEstateAds"])

    assert len(properties) == 2

    p1 = properties[0]
    assert p1.external_id == "ad-bienici-101"
    assert p1.source == "bienici"
    assert p1.price.amount == 420000.0
    assert p1.surface.square_meters == 48.0
    assert p1.property_type == PropertyType.APARTMENT
    assert p1.rooms == 3
    assert p1.bedrooms == 2
    assert p1.bathrooms == 1
    assert p1.floor == 3
    assert p1.has_elevator is True
    assert p1.has_balcony is True
    assert p1.has_cellar is True
    assert p1.charges_monthly == 120.0
    assert p1.property_tax_annual == 750.0
    assert p1.energy_grade == EnergyGrade.D
    assert p1.energy_consumption == 210.0
    assert p1.ghg_grade == "B"
    assert p1.ghg_emission == 8.0
    assert p1.department == "75"
    assert p1.district == 10
    assert p1.has_renovation_potential is True
    assert "elevator" in p1.features
    assert "balcony" in p1.features
    assert "cellar" in p1.features
    assert len(p1.images) == 2
    assert p1.coordinates is not None
    assert p1.coordinates.latitude == 48.8744
    assert p1.url == "https://www.bienici.com/annonce/ad-bienici-101"

    p2 = properties[1]
    assert p2.external_id == "ad-bienici-102"
    assert p2.property_type == PropertyType.HOUSE
    assert p2.energy_grade == EnergyGrade.B
    assert p2.has_garden is True
    assert p2.has_parking is True
    assert p2.parking_places == 2
    assert p2.department == "69"
    assert p2.district == 8

