import json

import httpx
import pytest

from backend.src.adapters.scrapers.bienici import BienIciAdapter
from backend.src.core.entities.raw_listing import RawListing
from backend.src.core.entities.value_objects import ContactType, EnergyGrade, PropertyType
from backend.src.core.use_cases.scan_listings import ScanFilter

SAMPLE_BIENICI_RESPONSE = {
    "total": 3,
    "realEstateAds": [
        {
            "id": "ad-bienici-101",
            "reference": "REF-101",
            "title": "Superbe T3 à rénover Lille Wazemmes",
            "propertyType": "flat",
            "adType": "buy",
            "price": 249000,
            "surfaceArea": 48.0,
            "roomsQuantity": 3,
            "bedroomsQuantity": 2,
            "bathroomsQuantity": 1,
            "toiletQuantity": 1,
            "floor": 3,
            "floorQuantity": 6,
            "hasElevator": True,
            "hasBalcony": True,
            "hasTerrace": False,
            "hasGarden": False,
            "hasCellar": True,
            "hasParking": False,
            "parkingPlacesQuantity": 0,
            "isFurnished": False,
            "city": "Lille",
            "postalCode": "59000",
            "departmentCode": "59",
            "region": "Hauts-de-France",
            "district": {"name": "Wazemmes", "code_insee": "59350"},
            "addressKnown": False,
            "publicationDate": "2026-12-01T10:00:00.000Z",
            "energyClassification": "D",
            "energyValue": 210.0,
            "greenhouseGazClassification": "B",
            "greenhouseGazValue": 8.0,
            "heating": "Collectif gaz",
            "yearOfConstruction": 1930,
            "accountType": "agency",
            "adCreatedByPro": True,
            "newProperty": False,
            "isRecent": False,
            "feesChargedTo": "purchaser",
            "agencyFeePercentage": 4.0,
            "isInCondominium": True,
            "description": (
                "Appartement travaux à prévoir avec charme de l'ancien, parquet moulures. "
                "Copropriété de 24 lots sans procédure. Idéal investisseur."
            ),
            "photos": [
                {"url": "https://photos.bienici.com/img1.jpg"},
                {"url": "https://photos.bienici.com/img2.jpg"},
            ],
            "blurInfo": {"position": {"lat": 50.6292, "lon": 3.0573}},
        },
        {
            "id": "ad-bienici-102",
            "title": "Maison familiale avec jardin",
            "propertyType": "house",
            "adType": "buy",
            "price": 310000,
            "surfaceArea": 110.0,
            "roomsQuantity": 5,
            "bedroomsQuantity": 3,
            "hasGarden": True,
            "parkingPlacesQuantity": 2,
            "city": "Lille",
            "postalCode": "59800",
            "departmentCode": "59",
            "energyClassification": "B",
            "energyValue": 90.0,
            "greenhouseGazClassification": "A",
            "greenhouseGazValue": 2.0,
            "description": "Belle maison au calme avec jardin.",
            "photos": [],
            "blurInfo": {"position": {"lat": 50.636, "lon": 3.063}},
        },
        {
            "id": "ad-bienici-103",
            "title": "Immeuble de rapport Lille Fives - Division possible",
            "propertyType": "building",
            "adType": "prestige",
            "price": 390000,
            "surfaceArea": 160.0,
            "city": "Lille",
            "postalCode": "59000",
            "departmentCode": "59",
            "accountType": "private",
            "adCreatedByPro": False,
            "feesChargedTo": "seller",
            "isInCondominium": True,
            "description": (
                "Vente directe particulier. Immeuble de rapport composé de 4 lots. "
                "Gros potentiel investisseur, division et colocation possible. Travaux à prévoir."
            ),
            "photos": [{"url": "https://photos.bienici.com/immeuble.jpg"}],
            "blurInfo": {"position": {"lat": 50.633, "lon": 3.087}},
        },
    ],
}


def test_bienici_parse_raw_ads_maps_domain_fields():
    adapter = BienIciAdapter()
    properties = adapter.parse_ads(SAMPLE_BIENICI_RESPONSE["realEstateAds"])

    assert len(properties) == 3

    p1 = properties[0]
    assert p1.external_id == "ad-bienici-101"
    assert p1.source == "bienici"
    assert p1.schema_version == "1.0.0"
    assert p1.price.amount == 249000.0
    assert p1.surface.square_meters == 48.0
    assert p1.property_type == PropertyType.APARTMENT
    assert p1.rooms == 3
    assert p1.bedrooms == 2
    assert p1.bathrooms == 1
    assert p1.toilets == 1
    assert p1.floor == 3
    assert p1.total_floors == 6
    assert p1.has_elevator is True
    assert p1.has_balcony is True
    assert p1.has_cellar is True
    assert p1.property_tax_annual is None
    assert p1.carrez_surface is None
    assert p1.agency_fees_included is True
    assert p1.agency_fee_percentage == 4.0
    assert p1.energy_grade == EnergyGrade.D
    assert p1.energy_consumption == 210.0
    assert p1.ghg_grade == "B"
    assert p1.ghg_emission == 8.0
    assert p1.city == "Lille"
    assert p1.postal_code == "59000"
    assert p1.department == "59"
    assert p1.neighborhood == "Wazemmes"
    assert p1.insee_code == "59350"
    assert p1.is_coprop is True
    assert p1.coprop_lots_count == 24
    assert p1.coprop_annual_charges is None
    assert p1.coprop_has_procedure is False
    assert p1.has_renovation_potential is True
    assert "elevator" in p1.features
    assert "balcony" in p1.features
    assert "cellar" in p1.features
    assert "renovation_potential" in p1.features
    assert "idéal investisseur" in p1.keywords_detected
    assert len(p1.images) == 2
    assert p1.photos_count == 2
    assert p1.published_at is not None
    assert p1.coordinates is not None
    assert p1.coordinates.latitude == 50.6292
    assert p1.coordinates.longitude == 3.0573
    assert p1.url == "https://www.bienici.com/annonce/ad-bienici-101"
    assert p1.contact_type == ContactType.AGENCY
    assert p1.construction_year == 1930

    p2 = properties[1]
    assert p2.property_type == PropertyType.HOUSE
    assert p2.postal_code == "59800"
    assert p2.has_garden is True
    assert p2.has_parking is True
    assert p2.parking_places == 2

    p3 = properties[2]
    assert p3.property_type == PropertyType.BUILDING
    assert p3.contact_type == ContactType.PRIVATE
    assert p3.is_private_seller is True
    assert p3.is_entire_building is True
    assert p3.is_subdividable is True
    assert p3.has_renovation_potential is True
    assert p3.agency_fees_included is False
    assert "colocation" in p3.keywords_detected
    assert "division" in p3.keywords_detected


def test_bienici_ml_features_and_serialization():
    adapter = BienIciAdapter()
    p3 = adapter.parse_ads(SAMPLE_BIENICI_RESPONSE["realEstateAds"])[2]

    ml_feats = p3.to_ml_features()
    assert ml_feats["price"] == 390000.0
    assert ml_feats["surface"] == 160.0
    assert ml_feats["property_type"] == "building"
    assert ml_feats["is_entire_building"] is True
    assert ml_feats["is_subdividable"] is True
    assert ml_feats["is_private_seller"] is True
    assert ml_feats["city"] == "Lille"
    assert ml_feats["department"] == "59"

    data = p3.to_dict()
    assert data["schema_version"] == "1.0.0"
    assert data["source"] == "bienici"


def test_bienici_map_raw_listing_preserves_complete_ad_payload():
    adapter = BienIciAdapter()
    ad = SAMPLE_BIENICI_RESPONSE["realEstateAds"][0]
    raw = RawListing(source="bienici", external_id="ad-bienici-101", payload=ad)

    prop = adapter.map_raw_listing(raw)

    assert prop is not None
    assert prop.external_id == "ad-bienici-101"
    assert prop.price.amount == 249000.0
    assert raw.payload["reference"] == "REF-101"
    assert raw.payload["blurInfo"]["position"]["lat"] == 50.6292
    assert raw.payload["adType"] == "buy"


def test_bienici_select_zone_ids_prefers_city_type_for_postal_code():
    items = [
        {
            "type": "alias-city",
            "name": "Fives",
            "postalCodes": ["59000"],
            "zoneIds": ["-99999"],
        },
        {
            "type": "city",
            "name": "Lille",
            "postalCodes": ["59000", "59800"],
            "zoneIds": ["-58404"],
        },
    ]

    assert BienIciAdapter._select_zone_ids(items, ScanFilter(postal_codes=("59000",))) == ["-58404"]
    assert BienIciAdapter._select_zone_ids(items, ScanFilter(postal_codes=("99999",))) == []


def test_bienici_request_params_use_zone_ids_and_filters():
    adapter = BienIciAdapter()
    criteria = ScanFilter(
        city="Lille",
        postal_codes=("59000",),
        min_price=100000.0,
        max_price=400000.0,
        min_surface=40.0,
        limit=20,
    )

    params = adapter._build_request_params(criteria, ["-58404"], size=20, offset=0)
    filters = json.loads(params["filters"])

    assert "city" not in filters
    assert "postalCode" not in filters
    assert filters["zoneIdsByTypes"] == {"zoneIds": ["-58404"]}
    assert filters["filterType"] == "buy"
    assert filters["propertyType"] == ["building", "flat", "house"]
    assert filters["minPrice"] == 100000
    assert filters["maxPrice"] == 400000
    assert filters["minArea"] == 40
    assert filters["size"] == 20
    assert filters["from"] == 0
    assert filters["onTheMarket"] == [True]
    assert params["extensionType"] == "extendedIfNoResult"


def test_bienici_parse_skips_ads_without_price_or_surface():
    adapter = BienIciAdapter()
    properties = adapter.parse_ads(
        [
            {"id": "missing-price", "price": 0, "surfaceArea": 50, "city": "Lille"},
            {"id": "missing-surface", "price": 200000, "surfaceArea": 0, "city": "Lille"},
        ]
    )

    assert properties == []


@pytest.mark.asyncio
async def test_bienici_fetch_listings_scopes_postal_code_and_skips_programmes(monkeypatch):
    calls: list[dict[str, object]] = []

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None, **kwargs):
            calls.append({"url": url, "params": params or {}})
            if "suggest.json" in str(url):
                return httpx.Response(
                    200,
                    json=[
                        {
                            "type": "city",
                            "name": "Lille",
                            "postalCodes": ["59000"],
                            "zoneIds": ["-58404"],
                        }
                    ],
                )
            ads = [
                {
                    "id": "in-scope",
                    "adType": "buy",
                    "propertyType": "flat",
                    "price": 200000,
                    "surfaceArea": 50,
                    "postalCode": "59000",
                    "city": "Lille",
                    "description": "Appartement",
                },
                {
                    "id": "out-of-scope",
                    "adType": "buy",
                    "propertyType": "flat",
                    "price": 200000,
                    "surfaceArea": 50,
                    "postalCode": "59800",
                    "city": "Lille",
                    "description": "Hors scope",
                },
                {
                    "id": "programme",
                    "adType": "buy",
                    "propertyType": "programme",
                    "price": 200000,
                    "surfaceArea": 50,
                    "postalCode": "59000",
                    "city": "Lille",
                    "description": "Programme neuf",
                },
            ]
            return httpx.Response(200, json={"total": 3, "realEstateAds": ads})

    monkeypatch.setattr(httpx, "AsyncClient", _FakeClient)
    adapter = BienIciAdapter()
    listings = await adapter.fetch_listings(ScanFilter(postal_codes=("59000",), limit=10))

    assert [listing.external_id for listing in listings] == ["in-scope"]
    assert len(calls) == 2
    assert calls[0]["params"] == {"q": "59000"}
    filters = json.loads(str(calls[1]["params"]["filters"]))
    assert filters["zoneIdsByTypes"] == {"zoneIds": ["-58404"]}


@pytest.mark.asyncio
async def test_bienici_fetch_raw_listings_preserves_complete_ad(monkeypatch):
    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None, **kwargs):
            if "suggest.json" in str(url):
                return httpx.Response(
                    200,
                    json=[
                        {
                            "type": "city",
                            "name": "Lille",
                            "postalCodes": ["59000"],
                            "zoneIds": ["-58404"],
                        }
                    ],
                )
            return httpx.Response(
                200,
                json={
                    "total": 1,
                    "realEstateAds": [SAMPLE_BIENICI_RESPONSE["realEstateAds"][0]],
                },
            )

    monkeypatch.setattr(httpx, "AsyncClient", _FakeClient)
    adapter = BienIciAdapter()

    raw_listings = await adapter.fetch_raw_listings(ScanFilter(postal_codes=("59000",), limit=10))

    assert len(raw_listings) == 1
    raw = raw_listings[0]
    assert raw.source == "bienici"
    assert raw.external_id == "ad-bienici-101"
    assert raw.payload == SAMPLE_BIENICI_RESPONSE["realEstateAds"][0]
    assert raw.url == "https://www.bienici.com/annonce/ad-bienici-101"


@pytest.mark.asyncio
async def test_bienici_empty_payload_returns_no_listings(monkeypatch):
    class _EmptyClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None, **kwargs):
            if "suggest.json" in str(url):
                return httpx.Response(
                    200,
                    json=[
                        {
                            "type": "city",
                            "name": "Lille",
                            "postalCodes": ["59000"],
                            "zoneIds": ["-58404"],
                        }
                    ],
                )
            return httpx.Response(200, json={"total": 0, "realEstateAds": []})

    monkeypatch.setattr(httpx, "AsyncClient", _EmptyClient)
    adapter = BienIciAdapter()

    assert await adapter.fetch_listings(ScanFilter(postal_codes=("59000",))) == []


DETAIL_AD = {
    **SAMPLE_BIENICI_RESPONSE["realEstateAds"][0],
    "isInCondominium": True,
    "annualCondominiumFees": 720,
    "condominiumLotsQuantity": 24,
    "isCondominiumInProcedure": False,
    "condominiumDetailedProcedure": None,
    "energyPerformanceDiagnosticDate": "2026-12-01",
    "minEnergyConsumption": 500,
    "maxEnergyConsumption": 900,
    "heating": "radiateur électrique individuel",
    "priceWithoutFees": 239423,
    "feesChargedTo": "purchaser",
    "isExclusiveSaleMandate": True,
    "priceHasDecreased": True,
    "hasGeorisquesMention": True,
    "opticalFiberStatus": "deploye",
    "hasParking": True,
    "parkingPlacesQuantity": 1,
    "hasGarage": True,
    "garagesQuantity": 1,
    "landSurfaceArea": 12,
    "generatedTitle": "T3 rénové Lille Wazemmes",
    "contactRelativeData": {
        "agencyNameToDisplay": "IAD Lille",
        "contactNameToDisplay": "IAD Lille",
        "phoneToDisplay": "0600000000",
        "hasEmailToDisplay": True,
        "hasPhoneToDisplay": True,
        "address": {"city": "Lille"},
    },
}


def test_bienici_apply_detail_merges_investment_profile_and_mirrored_fields():
    from dataclasses import replace
    from datetime import UTC, datetime

    adapter = BienIciAdapter()
    raw = RawListing(
        source="bienici",
        external_id="ad-bienici-101",
        payload=SAMPLE_BIENICI_RESPONSE["realEstateAds"][0],
    )
    entity = adapter.map_raw_listing(raw)
    assert entity is not None
    fetched_at = datetime(2026, 12, 18, 9, 0, tzinfo=UTC)
    detailed = raw.with_detail(DETAIL_AD, fetched_at=fetched_at)

    enriched = adapter.apply_detail(detailed, replace(entity, description=""))

    assert enriched.investment.detail_fetched_at == fetched_at
    assert enriched.investment.detail_url == "https://www.bienici.com/annonce/ad-bienici-101"
    assert enriched.investment.is_exclusive is True
    assert enriched.investment.is_coprop is True
    assert enriched.investment.coprop_lots_count == 24
    assert enriched.investment.coprop_annual_charges == 720.0
    assert enriched.investment.charges_monthly == 60.0
    assert enriched.investment.coprop_has_procedure is False
    assert enriched.investment.price_without_fees == 239423.0
    assert enriched.investment.fees_charged_to == "purchaser"
    assert enriched.investment.price_reduced is True
    assert enriched.investment.dpe_date == "2026-12-01"
    assert enriched.investment.energy_cost_annual_min == 500.0
    assert enriched.investment.energy_cost_annual_max == 900.0
    assert enriched.investment.energy_cost_reference_year == 2026
    assert enriched.investment.has_fiber is True
    assert enriched.investment.has_parking is True
    assert enriched.investment.parking_places == 1
    assert enriched.investment.has_garage is True
    assert enriched.investment.has_georisques_mention is True
    assert enriched.investment.agency_name == "IAD Lille"
    assert enriched.investment.agency_city == "Lille"
    assert enriched.investment.seller_type == "agency"
    assert enriched.investment.has_contact_email is True
    assert enriched.investment.has_contact_phone is True
    assert enriched.coprop_annual_charges == 720.0
    assert enriched.charges_monthly == 60.0
    assert enriched.is_coprop is True
    assert enriched.coprop_lots_count == 24
    assert enriched.parking_places == 1
    assert enriched.description
    assert enriched.images


@pytest.mark.asyncio
async def test_bienici_fetch_detail_requests_ad_json_and_attaches_payload(monkeypatch):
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
            return httpx.Response(200, json=DETAIL_AD)

    monkeypatch.setattr(httpx, "AsyncClient", _FakeClient)
    adapter = BienIciAdapter()
    raw = RawListing(
        source="bienici",
        external_id="ad-bienici-101",
        payload=SAMPLE_BIENICI_RESPONSE["realEstateAds"][0],
    )

    detailed = await adapter.fetch_detail(raw)

    assert calls == [
        {
            "url": "https://www.bienici.com/realEstateAd.json",
            "params": {"id": "ad-bienici-101"},
        }
    ]
    assert detailed.detail_payload == DETAIL_AD
    assert detailed.detail_fetched_at is not None
    assert raw.detail_payload is None
