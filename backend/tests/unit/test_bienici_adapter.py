import pytest

from backend.src.adapters.scrapers.bienici import BienIciAdapter
from backend.src.core.entities.value_objects import EnergyGrade, PropertyType

SAMPLE_BIENICI_RESPONSE = {
    "realEstateAds": [
        {
            "id": "ad-bienici-101",
            "title": "Superbe T3 rénové Paris 10ème",
            "propertyType": "flat",
            "price": 420000,
            "surfaceArea": 48.0,
            "roomsQuantity": 3,
            "bedroomsQuantity": 2,
            "city": "Paris",
            "postalCode": "75010",
            "energyClassification": "D",
            "description": "Appartement avec charme de l ancien, parquet moulures.",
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
    assert p1.energy_grade == EnergyGrade.D
    assert len(p1.images) == 2
    assert p1.coordinates is not None
    assert p1.coordinates.latitude == 48.8744
    assert p1.url == "https://www.bienici.com/annonce/ad-bienici-101"

    p2 = properties[1]
    assert p2.external_id == "ad-bienici-102"
    assert p2.property_type == PropertyType.HOUSE
    assert p2.energy_grade == EnergyGrade.B
