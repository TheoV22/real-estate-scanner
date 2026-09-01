from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.src.adapters.api.main import create_app
from backend.src.adapters.notifications.in_memory import InMemoryNotificationAdapter
from backend.src.adapters.scrapers.bienici import BienIciAdapter
from backend.src.adapters.storage.excel_repository import ExcelPropertyRepository
from backend.src.core.use_cases.evaluate_deal import EvaluateDealUseCase
from backend.src.core.use_cases.get_properties import GetPropertiesUseCase
from backend.src.core.use_cases.scan_listings import ScanListingsUseCase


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
