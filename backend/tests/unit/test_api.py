from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.src.adapters.api.main import create_app
from backend.src.adapters.notifications.in_memory import InMemoryNotificationAdapter
from backend.src.adapters.scrapers.bienici import BienIciAdapter
from backend.src.adapters.storage.excel_repository import ExcelPropertyRepository
from backend.src.core.entities.property import PropertyEntity
from backend.src.core.entities.value_objects import Price, PropertyType, SurfaceArea
from backend.src.core.use_cases.evaluate_deal import EvaluateDealUseCase
from backend.src.core.use_cases.get_properties import GetPropertiesUseCase
from backend.src.core.use_cases.scan_listings import ScanFilter, ScanListingsUseCase


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    excel_path = tmp_path / "test_api_props.xlsx"
    repo = ExcelPropertyRepository(file_path=excel_path)
    evaluator = EvaluateDealUseCase()
    scraper = BienIciAdapter()
    notifier = InMemoryNotificationAdapter()
    scanner = ScanListingsUseCase([scraper], repo, evaluator, notifier)
    getter = GetPropertiesUseCase(repo)

    app = create_app(
        repository=repo,
        scanner_use_case=scanner,
        get_properties_use_case=getter,
        evaluator=evaluator,
    )
    return TestClient(app)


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

    # Fetch properties after scan
    list_resp = client.get("/api/properties")
    assert list_resp.status_code == 200
    properties = list_resp.json()
    assert len(properties) >= 1
    assert "valuation" in properties[0]
    assert "price_per_sqm" in properties[0]


class _LocationEchoSource:
    """Network-free source returning one listing per requested postal code."""

    async def fetch_listings(self, scan_filter: ScanFilter) -> list[PropertyEntity]:
        city = scan_filter.city or "Unknown"
        codes = scan_filter.postal_codes or ("00000",)
        return [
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
            for code in codes
        ]


def test_scan_lille_and_filter_properties_by_postal_codes(tmp_path: Path):
    repo = ExcelPropertyRepository(file_path=tmp_path / "lille_api.xlsx")
    scanner = ScanListingsUseCase([_LocationEchoSource()], repo, EvaluateDealUseCase())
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


def test_scan_rejects_malformed_postal_code(client: TestClient):
    response = client.post("/api/scan", json={"city": "Lille", "postal_codes": ["59"]})

    assert response.status_code == 422
