"""FastAPI application entrypoint."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.src.adapters.api.routes.properties import get_properties_service
from backend.src.adapters.api.routes.properties import router as properties_router
from backend.src.adapters.api.routes.scan import get_scanner_service
from backend.src.adapters.api.routes.scan import router as scan_router
from backend.src.adapters.notifications.in_memory import InMemoryNotificationAdapter
from backend.src.adapters.scrapers.bienici import BienIciAdapter
from backend.src.adapters.scrapers.notaires import NotairesAdapter
from backend.src.adapters.scrapers.paruvendu import ParuVenduAdapter
from backend.src.adapters.storage.excel_repository import ExcelPropertyRepository
from backend.src.adapters.storage.jsonl_raw_repository import JsonlRawListingRepository
from backend.src.core.use_cases.evaluate_deal import EvaluateDealUseCase
from backend.src.core.use_cases.get_properties import GetPropertiesUseCase
from backend.src.core.use_cases.scan_listings import ScanListingsUseCase
from backend.src.ports.listing_source import ListingSourcePort
from backend.src.ports.raw_listing_repository import RawListingRepositoryPort


def create_app(
    repository: ExcelPropertyRepository | None = None,
    scanner_use_case: ScanListingsUseCase | None = None,
    get_properties_use_case: GetPropertiesUseCase | None = None,
    evaluator: EvaluateDealUseCase | None = None,
    raw_repository: RawListingRepositoryPort | None = None,
) -> FastAPI:
    """Application factory wiring hexagonal dependencies."""
    app = FastAPI(
        title="Real Estate Scanner API",
        version="0.1.0",
        description="REST API for scanning, evaluating, and exporting French real estate deals",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    repo = repository or ExcelPropertyRepository()
    eval_uc = evaluator or EvaluateDealUseCase()
    get_uc = get_properties_use_case or GetPropertiesUseCase(repo)
    if not scanner_use_case:
        scrapers: list[ListingSourcePort] = [
            BienIciAdapter(),
            ParuVenduAdapter(),
            NotairesAdapter(),
        ]
        notifier = InMemoryNotificationAdapter()
        scanner_use_case = ScanListingsUseCase(
            listing_sources=scrapers,
            repository=repo,
            evaluator=eval_uc,
            notifier=notifier,
            raw_repository=raw_repository or JsonlRawListingRepository(),
        )

    app.dependency_overrides[get_properties_service] = lambda: get_uc
    app.dependency_overrides[get_scanner_service] = lambda: scanner_use_case

    app.include_router(properties_router)
    app.include_router(scan_router)

    @app.get("/")
    async def root() -> dict[str, str]:
        return {
            "message": "Real Estate Scanner API is active.",
            "docs": "/docs",
            "frontend": "http://localhost:3000",
            "health": "/api/health",
        }

    @app.get("/api/health")
    async def health_check() -> dict[str, str]:
        return {"status": "ok", "app": "real-estate-scanner"}

    return app


app = create_app()
