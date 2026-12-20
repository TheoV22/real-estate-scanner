"""FastAPI routes for executing scans."""

from typing import Annotated

from fastapi import APIRouter, Depends

from backend.src.adapters.api.schemas import (
    PropertySummaryResponseSchema,
    ScanRequestSchema,
    ScanResponseSchema,
)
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
        new_properties=[
            PropertySummaryResponseSchema.from_entity(p) for p in result.new_properties
        ],
    )
