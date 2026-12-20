from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.src.adapters.api.main import create_app
from backend.src.adapters.storage.excel_repository import ExcelPropertyRepository
from backend.src.core.entities.property import PropertyEntity
from backend.src.core.entities.raw_listing import RawListing
from backend.src.core.entities.value_objects import Price, PropertyType, SurfaceArea
from backend.src.core.errors import PortalBlockedError, ScrapingError
from backend.src.core.use_cases.enrich_listings import EnrichPropertyUseCase
from backend.src.core.use_cases.get_properties import GetPropertiesUseCase
from backend.src.core.use_cases.scan_listings import ScanFilter, ScanListingsUseCase


def _raw_listing(entity: PropertyEntity) -> RawListing:
    return RawListing(
        source=entity.source,
        external_id=entity.external_id,
        url=entity.url,
        payload={"entity": entity},
    )


def _map_raw_listing(raw: RawListing) -> PropertyEntity | None:
    entity = raw.payload.get("entity")
    return entity if isinstance(entity, PropertyEntity) else None


class _StaticListingSource:
    """Network-free source returning one listing for the requested scope."""

    async def fetch_raw_listings(self, scan_filter: ScanFilter) -> list[RawListing]:
        postal_code = (scan_filter.postal_codes or ("69001",))[0]
        city = scan_filter.city or "Lyon"
        entity = PropertyEntity(
            id=f"static-{postal_code}",
            source="fake",
            external_id=f"static-{postal_code}",
            title=f"Listing {city} {postal_code}",
            property_type=PropertyType.APARTMENT,
            price=Price(200000.0),
            surface=SurfaceArea(50.0),
            city=city,
            postal_code=postal_code,
            url=f"https://example.com/{postal_code}",
        )
        return [_raw_listing(entity)]

    def map_raw_listing(self, raw: RawListing) -> PropertyEntity | None:
        return _map_raw_listing(raw)


class _UnscopedListingSource:
    """Returns one in-scope and one out-of-scope listing regardless of the filter."""

    async def fetch_raw_listings(self, scan_filter: ScanFilter) -> list[RawListing]:
        return [
            _raw_listing(
                PropertyEntity(
                    id="lille-59000",
                    source="fake",
                    external_id="lille-59000",
                    title="Lille listing",
                    property_type=PropertyType.APARTMENT,
                    price=Price(200000.0),
                    surface=SurfaceArea(50.0),
                    city="Lille",
                    postal_code="59000",
                    url="https://example.com/lille",
                )
            ),
            _raw_listing(
                PropertyEntity(
                    id="paris-75001",
                    source="fake",
                    external_id="paris-75001",
                    title="Paris listing",
                    property_type=PropertyType.APARTMENT,
                    price=Price(400000.0),
                    surface=SurfaceArea(50.0),
                    city="Paris",
                    postal_code="75001",
                    url="https://example.com/paris",
                )
            ),
        ]

    def map_raw_listing(self, raw: RawListing) -> PropertyEntity | None:
        return _map_raw_listing(raw)


class _InMemoryRawRepository:
    def __init__(self) -> None:
        self.saved: list[RawListing] = []

    async def save_raw_listings(self, listings: list[RawListing]) -> int:
        self.saved.extend(listings)
        return len(listings)

    async def get_raw_listing(self, source: str, external_id: str) -> RawListing | None:
        for listing in reversed(self.saved):
            if listing.source == source and listing.external_id == external_id:
                return listing
        return None

    async def list_raw_listings(self, source: str | None = None) -> list[RawListing]:
        if source is None:
            return list(self.saved)
        return [listing for listing in self.saved if listing.source == source]


class _FakeDetailSource:
    source_name = "fake"
    detail_delay_seconds = 0.0

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.fetch_calls = 0

    async def fetch_detail(self, raw: RawListing) -> RawListing:
        self.fetch_calls += 1
        if self.error is not None:
            raise self.error
        return raw.with_detail(
            {"description": "Detail-page description"},
            fetched_at=datetime.now(UTC),
        )

    def apply_detail(self, raw: RawListing, entity: PropertyEntity) -> PropertyEntity:
        description = (raw.detail_payload or {}).get("description")
        if not isinstance(description, str):
            return entity
        features = sorted(set(entity.features) | {"elevator"})
        return replace(entity, description=description, features=features)


def _build_client(
    tmp_path: Path,
    *,
    detail_source: _FakeDetailSource | None = None,
    store_raw: bool = True,
) -> tuple[TestClient, _InMemoryRawRepository]:
    repo = ExcelPropertyRepository(file_path=tmp_path / "test_api_props.xlsx")
    raw_repo = _InMemoryRawRepository()
    scanner = ScanListingsUseCase(
        [_StaticListingSource()],
        repo,
        raw_repository=raw_repo if store_raw else None,
    )
    enricher = EnrichPropertyUseCase(
        detail_sources=[detail_source or _FakeDetailSource()],
        repository=repo,
        raw_repository=raw_repo,
    )
    app = create_app(
        repository=repo,
        scanner_use_case=scanner,
        get_properties_use_case=GetPropertiesUseCase(repo),
        enrich_property_use_case=enricher,
        raw_repository=raw_repo,
    )
    return TestClient(app), raw_repo


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    test_client, _ = _build_client(tmp_path)
    return test_client


def test_root_endpoint(client: TestClient):
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "message" in data
    assert "docs" in data


def test_health_check(client: TestClient):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_list_properties_empty(client: TestClient):
    response = client.get("/api/properties")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) == 0


def test_trigger_scan_and_fetch_properties(client: TestClient):
    scan_resp = client.post(
        "/api/scan",
        json={"city": "Lyon", "limit": 10, "max_price": 400000},
    )
    assert scan_resp.status_code == 200
    scan_data = scan_resp.json()
    assert "scanned_count" in scan_data
    assert "new_count" in scan_data
    assert scan_data["new_count"] >= 1
    assert "high_yield_count" not in scan_data

    # Fetch properties after scan
    list_resp = client.get("/api/properties")
    assert list_resp.status_code == 200
    properties = list_resp.json()
    assert len(properties) >= 1
    assert "valuation" not in properties[0]
    assert "price_per_sqm" in properties[0]


class _LocationEchoSource:
    """Network-free source returning one listing per requested postal code."""

    async def fetch_raw_listings(self, scan_filter: ScanFilter) -> list[RawListing]:
        city = scan_filter.city or "Unknown"
        codes = scan_filter.postal_codes or ("00000",)
        return [
            _raw_listing(
                PropertyEntity(
                    id=f"echo-{code}",
                    source="fake",
                    external_id=f"echo-{code}",
                    title=f"Listing {city} {code}",
                    property_type=PropertyType.APARTMENT,
                    price=Price(200000.0),
                    surface=SurfaceArea(50.0),
                    city=city,
                    postal_code=code,
                    url=f"https://example.com/{code}",
                )
            )
            for code in codes
        ]

    def map_raw_listing(self, raw: RawListing) -> PropertyEntity | None:
        return _map_raw_listing(raw)


def test_scan_lille_and_filter_properties_by_postal_codes(tmp_path: Path):
    repo = ExcelPropertyRepository(file_path=tmp_path / "lille_api.xlsx")
    scanner = ScanListingsUseCase([_LocationEchoSource()], repo)
    app = create_app(
        repository=repo,
        scanner_use_case=scanner,
        get_properties_use_case=GetPropertiesUseCase(repo),
    )
    client = TestClient(app)

    scan_resp = client.post(
        "/api/scan",
        json={"city": "Lille", "postal_codes": ["59000", "59800"], "limit": 10},
    )
    assert scan_resp.status_code == 200
    assert scan_resp.json()["new_count"] == 2

    both = client.get(
        "/api/properties",
        params=[("postal_codes", "59000"), ("postal_codes", "59800")],
    )
    assert both.status_code == 200
    assert {p["postal_code"] for p in both.json()} == {"59000", "59800"}

    only_59000 = client.get("/api/properties", params={"postal_codes": "59000"})
    assert only_59000.status_code == 200
    assert [p["postal_code"] for p in only_59000.json()] == ["59000"]


def test_scan_response_excludes_out_of_scope_postal_codes(tmp_path: Path):
    repo = ExcelPropertyRepository(file_path=tmp_path / "scoped_api.xlsx")
    scanner = ScanListingsUseCase([_UnscopedListingSource()], repo)
    app = create_app(
        repository=repo,
        scanner_use_case=scanner,
        get_properties_use_case=GetPropertiesUseCase(repo),
    )
    client = TestClient(app)

    response = client.post(
        "/api/scan",
        json={"postal_codes": ["59000"], "limit": 10},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["scanned_count"] == 1
    assert data["new_count"] == 1
    assert [p["postal_code"] for p in data["new_properties"]] == ["59000"]


def test_scan_rejects_malformed_postal_code(client: TestClient):
    response = client.post("/api/scan", json={"city": "Lille", "postal_codes": ["59"]})

    assert response.status_code == 422


def test_list_response_matches_slim_frontend_contract(client: TestClient):
    scan_resp = client.post("/api/scan", json={"city": "Lyon", "limit": 10})
    assert scan_resp.status_code == 200

    properties = client.get("/api/properties").json()
    assert properties
    assert set(properties[0]) == {
        "id",
        "source",
        "external_id",
        "title",
        "property_type",
        "price",
        "surface",
        "price_per_sqm",
        "city",
        "postal_code",
        "url",
        "rooms",
        "bedrooms",
        "energy_grade",
        "images",
        "created_at",
    }


def test_detail_response_matches_full_frontend_contract(client: TestClient):
    scan_resp = client.post("/api/scan", json={"city": "Lyon", "limit": 10})
    assert scan_resp.status_code == 200
    property_id = client.get("/api/properties").json()[0]["id"]

    response = client.get(f"/api/properties/{property_id}")

    assert response.status_code == 200
    detail = response.json()
    assert detail["id"] == property_id
    assert detail["description"] == ""
    assert detail["investment"]["price_history"] == []
    assert detail["investment"]["is_coprop"] is None
    assert detail["investment"]["energy_grade"] == "UNKNOWN"
    assert "valuation" not in detail
    assert "proximity" not in detail["investment"]


def test_get_property_detail_returns_404_for_unknown_id(client: TestClient):
    response = client.get("/api/properties/does-not-exist")

    assert response.status_code == 404


def test_enrich_property_persists_detail_and_is_fresh_on_repeat(tmp_path: Path):
    detail_source = _FakeDetailSource()
    client, _ = _build_client(tmp_path, detail_source=detail_source)
    scan_resp = client.post("/api/scan", json={"city": "Lyon", "limit": 10})
    assert scan_resp.status_code == 200
    property_id = client.get("/api/properties").json()[0]["id"]

    enrich_resp = client.post(f"/api/properties/{property_id}/enrich")

    assert enrich_resp.status_code == 200
    enriched = enrich_resp.json()
    assert enriched["description"] == "Detail-page description"
    assert "elevator" in enriched["features"]
    assert enriched["investment"]["detail_url"] == "https://example.com/69001"

    detail = client.get(f"/api/properties/{property_id}").json()
    assert detail["description"] == "Detail-page description"

    repeat_resp = client.post(f"/api/properties/{property_id}/enrich")
    assert repeat_resp.status_code == 200
    assert detail_source.fetch_calls == 1


def test_enrich_unknown_property_returns_404(tmp_path: Path):
    client, _ = _build_client(tmp_path)

    response = client.post("/api/properties/missing-id/enrich")

    assert response.status_code == 404


def test_enrich_without_raw_payload_returns_409(tmp_path: Path):
    client, _ = _build_client(tmp_path, store_raw=False)
    scan_resp = client.post("/api/scan", json={"city": "Lyon", "limit": 10})
    assert scan_resp.status_code == 200
    property_id = client.get("/api/properties").json()[0]["id"]

    response = client.post(f"/api/properties/{property_id}/enrich")

    assert response.status_code == 409


def test_enrich_blocked_source_returns_503(tmp_path: Path):
    detail_source = _FakeDetailSource(error=PortalBlockedError("captcha"))
    client, _ = _build_client(tmp_path, detail_source=detail_source)
    scan_resp = client.post("/api/scan", json={"city": "Lyon", "limit": 10})
    assert scan_resp.status_code == 200
    property_id = client.get("/api/properties").json()[0]["id"]

    response = client.post(f"/api/properties/{property_id}/enrich")

    assert response.status_code == 503


def test_enrich_scraping_failure_returns_503(tmp_path: Path):
    detail_source = _FakeDetailSource(error=ScrapingError("upstream failed"))
    client, _ = _build_client(tmp_path, detail_source=detail_source)
    scan_resp = client.post("/api/scan", json={"city": "Lyon", "limit": 10})
    assert scan_resp.status_code == 200
    property_id = client.get("/api/properties").json()[0]["id"]

    response = client.post(f"/api/properties/{property_id}/enrich")

    assert response.status_code == 503
