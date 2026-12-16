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
            "surfaceAreaCarrez": 46.5,
            "terraceSurface": 8.0,
            "roomsQuantity": 3,
            "bedroomsQuantity": 2,
            "bathroomsQuantity": 1,
            "toiletsQuantity": 1,
            "floor": 3,
            "floorsQuantity": 6,
            "hasElevator": True,
            "hasBalcony": True,
            "hasCellar": True,
            "charges": 120,
            "propertyTax": 750,
            "city": "Paris - 10ème Arrondissement",
            "postalCode": "75010",
            "inseeCode": "75110",
            "district": {"name": "Canal Saint-Martin"},
            "orientation": "SUD",
            "publicationDate": "2026-03-01T10:00:00.000Z",
            "energyClassification": "D",
            "energyValue": 210.0,
            "greenhouseGasesClassification": "B",
            "greenhouseGasesValue": 8.0,
            "contactType": "agency",
            "condominiumLots": 24,
            "annualCharges": 1440.0,
            "condominiumProcedure": False,
            "description": (
                "Appartement travaux à prévoir avec charme de l ancien, parquet moulures. "
                "Copropriété de 24 lots sans procédure. Idéal investisseur."
            ),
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
            "landSurface": 300.0,
            "roomsQuantity": 5,
            "bedroomsQuantity": 3,
            "hasGarden": True,
            "parkingPlacesQuantity": 2,
            "city": "Lyon",
            "postalCode": "69008",
            "energyClassification": "B",
            "description": "Belle maison au calme avec jardin.",
            "photos": [],
            "lat": 45.7485,
            "lng": 4.8467,
        },
        {
            "id": "ad-bienici-103",
            "title": "Immeuble de rapport Lille Wazemmes - Division possible",
            "propertyType": "immeuble",
            "price": 390000,
            "surfaceArea": 160.0,
            "landSurface": 100.0,
            "city": "Lille",
            "postalCode": "59000",
            "contactType": "particular",
            "condominiumLots": 4,
            "annualCharges": 800.0,
            "description": (
                "Vente directe particulier. Immeuble de rapport composé de 4 lots. "
                "Gros potentiel investisseur, division et colocation possible. Travaux à prévoir."
            ),
            "photos": [{"url": "https://photos.bienici.com/immeuble.jpg"}],
            "lat": 50.6292,
            "lng": 3.0573,
        },
    ]
}


@pytest.mark.asyncio
async def test_bienici_parse_raw_ads():
    adapter = BienIciAdapter()
    properties = adapter.parse_ads(SAMPLE_BIENICI_RESPONSE["realEstateAds"])

    assert len(properties) == 3

    p1 = properties[0]
    assert p1.external_id == "ad-bienici-101"
    assert p1.source == "bienici"
    assert p1.schema_version == "1.0.0"
    assert p1.price.amount == 420000.0
    assert p1.surface.square_meters == 48.0
    assert p1.carrez_surface == 46.5
    assert p1.balcony_terrace_surface == 8.0
    assert p1.property_type == PropertyType.APARTMENT
    assert p1.rooms == 3
    assert p1.bedrooms == 2
    assert p1.bathrooms == 1
    assert p1.toilets == 1
    assert p1.floor == 3
    assert p1.total_floors == 6
    assert p1.exposure == "SUD"
    assert p1.has_elevator is True
    assert p1.has_balcony is True
    assert p1.has_cellar is True
    assert p1.charges_monthly == 120.0
    assert p1.property_tax_annual == 750.0
    assert p1.energy_grade == EnergyGrade.D
    assert p1.energy_consumption == 210.0
    assert p1.ghg_grade == "B"
    assert p1.ghg_emission == 8.0
    assert p1.city == "Paris"
    assert p1.postal_code == "75010"
    assert p1.department == "75"
    assert p1.district == 10
    assert p1.neighborhood == "Canal Saint-Martin"
    assert p1.insee_code == "75110"
    assert p1.is_coprop is True
    assert p1.coprop_lots_count == 24
    assert p1.coprop_annual_charges == 1440.0
    assert p1.coprop_charges_per_lot == 60.0
    assert p1.coprop_has_procedure is False
    assert p1.has_renovation_potential is True
    assert "elevator" in p1.features
    assert "balcony" in p1.features
    assert "cellar" in p1.features
    assert "renovation_potential" in p1.features
    assert "immeuble" not in p1.keywords_detected
    assert "idéal investisseur" in p1.keywords_detected
    assert len(p1.images) == 2
    assert p1.photos_count == 2
    assert p1.published_at is not None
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
    assert p2.land_surface == 300.0
    assert p2.department == "69"
    assert p2.district == 8

    p3 = properties[2]
    assert p3.external_id == "ad-bienici-103"
    assert p3.property_type == PropertyType.BUILDING
    assert p3.is_private_seller is True
    assert p3.city == "Lille"
    assert p3.department == "59"
    assert p3.is_entire_building is True
    assert p3.is_subdividable is True
    assert p3.has_renovation_potential is True
    assert p3.coprop_lots_count == 4
    assert p3.coprop_annual_charges == 800.0
    assert p3.coprop_charges_per_lot == 200.0
    assert "colocation" in p3.keywords_detected
    assert "division" in p3.keywords_detected


@pytest.mark.asyncio
async def test_bienici_ml_features_and_serialization():
    adapter = BienIciAdapter()
    properties = adapter.parse_ads(SAMPLE_BIENICI_RESPONSE["realEstateAds"])
    p3 = properties[2]

    ml_feats = p3.to_ml_features()
    assert isinstance(ml_feats, dict)
    assert ml_feats["price"] == 390000.0
    assert ml_feats["surface"] == 160.0
    assert ml_feats["property_type"] == "building"
    assert ml_feats["is_entire_building"] is True
    assert ml_feats["is_subdividable"] is True
    assert ml_feats["is_private_seller"] is True
    assert ml_feats["city"] == "Lille"
    assert ml_feats["department"] == "59"

    d = p3.to_dict()
    assert d["schema_version"] == "1.0.0"
    assert d["source"] == "bienici"
    assert d["is_entire_building"] is True


@pytest.mark.asyncio
async def test_bienici_fallback_and_filter_building():
    from backend.src.core.use_cases.scan_listings import ScanFilter

    adapter = BienIciAdapter()
    filter_lille = ScanFilter(
        city="Lille",
        postal_codes=("59000",),
        min_price=100000.0,
        max_price=400000.0,
        min_surface=40.0,
        limit=20,
    )

    query_params = adapter._build_filters_param(filter_lille)
    assert "filters" in query_params
    import json

    f = json.loads(query_params["filters"])
    assert f["city"] == "Lille"
    assert f["postalCode"] == "59000"
    assert f["minPrice"] == 100000
    assert f["maxPrice"] == 400000
    assert f["minArea"] == 40
    assert f["size"] == 20

    fallback = adapter._generate_fallback_listings(filter_lille)
    assert len(fallback) >= 3
    for p in fallback:
        assert p.source == "bienici"
        assert p.city == "Lille"
        assert p.postal_code == "59000"
        assert p.schema_version == "1.0.0"


@pytest.mark.asyncio
async def test_bienici_fallback_uses_requested_postal_code():
    from backend.src.core.use_cases.scan_listings import ScanFilter

    adapter = BienIciAdapter()
    fallback = adapter._generate_fallback_listings(
        ScanFilter(city="Lille", postal_codes=("59800",))
    )

    assert fallback
    assert all(p.postal_code == "59800" for p in fallback)
    assert all(p.department == "59" for p in fallback)
