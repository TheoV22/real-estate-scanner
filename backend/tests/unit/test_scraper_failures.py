"""Scraper adapters must fail loudly instead of fabricating fallback listings."""

import httpx
import pytest

from backend.src.adapters.scrapers.bienici import BienIciAdapter
from backend.src.adapters.scrapers.notaires import NotairesAdapter
from backend.src.adapters.scrapers.paruvendu import ParuVenduAdapter
from backend.src.core.errors import ScrapingError
from backend.src.core.use_cases.scan_listings import ScanFilter

ADAPTERS = [BienIciAdapter, ParuVenduAdapter, NotairesAdapter]
SCAN_FILTER = ScanFilter(city="Lille", postal_codes=("59000",), limit=10)


class _TransportFailureClient:
    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def get(self, *args, **kwargs):
        raise httpx.ConnectError("network down")


class _HttpFailureClient:
    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def get(self, *args, **kwargs):
        return httpx.Response(503)


@pytest.mark.parametrize("adapter_cls", ADAPTERS)
@pytest.mark.asyncio
async def test_adapter_raises_scraping_error_on_transport_failure(monkeypatch, adapter_cls):
    monkeypatch.setattr(httpx, "AsyncClient", _TransportFailureClient)

    with pytest.raises(ScrapingError):
        await adapter_cls().fetch_listings(SCAN_FILTER)


@pytest.mark.parametrize("adapter_cls", ADAPTERS)
@pytest.mark.asyncio
async def test_adapter_raises_scraping_error_on_non_200(monkeypatch, adapter_cls):
    monkeypatch.setattr(httpx, "AsyncClient", _HttpFailureClient)

    with pytest.raises(ScrapingError):
        await adapter_cls().fetch_listings(SCAN_FILTER)
