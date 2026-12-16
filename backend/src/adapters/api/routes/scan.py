"""FastAPI routes for executing scans."""

from typing import Annotated

from fastapi import APIRouter, Depends

from backend.src.adapters.api.schemas import (
    PropertyResponseSchema,
    ScanRequestSchema,
    ScanResponseSchema,
)
from backend.src.core.use_cases.evaluate_deal import DEFAULT_CITY_PRICES, DEFAULT_CITY_RENTS
from backend.src.core.use_cases.scan_listings import ScanFilter, ScanListingsUseCase

router = APIRouter(prefix="/api", tags=["Scanner"])


def get_scanner_service() -> ScanListingsUseCase:
    raise NotImplementedError("Dependency injected at app creation")


@router.post("/scan", response_model=ScanResponseSchema)
async def trigger_scan(
    payload: ScanRequestSchema,
    service: Annotated[ScanListingsUseCase, Depends(get_scanner_service)],
) -> ScanResponseSchema:
    """Execute on-demand scan across supported real estate portals."""
    criteria = ScanFilter(
        city=payload.city,
        postal_codes=tuple(payload.postal_codes or ()),
        min_price=payload.min_price,
        max_price=payload.max_price,
        min_surface=payload.min_surface,
        property_type=payload.property_type,
        limit=payload.limit,
    )
    result = await service.execute(criteria)
    return ScanResponseSchema(
        scanned_count=result.scanned_count,
        new_count=result.new_count,
        duplicate_count=result.duplicate_count,
        high_yield_count=result.high_yield_count,
        new_properties=[PropertyResponseSchema.from_entity(p) for p in result.new_properties],
    )


@router.get("/benchmarks")
async def get_benchmarks() -> dict[str, dict[str, float]]:
    """Get market benchmark prices and rents per square meter for French cities."""
    return {
        "prices_per_sqm": DEFAULT_CITY_PRICES,
        "rents_per_sqm": DEFAULT_CITY_RENTS,
    }
