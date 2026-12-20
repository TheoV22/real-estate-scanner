"""FastAPI routes for querying, enriching, and exporting properties."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse

from backend.src.adapters.api.schemas import (
    PropertyDetailResponseSchema,
    PropertySummaryResponseSchema,
)
from backend.src.core.use_cases.enrich_listings import (
    EnrichPropertyStatus,
    EnrichPropertyUseCase,
)
from backend.src.core.use_cases.get_properties import GetPropertiesUseCase

router = APIRouter(prefix="/api/properties", tags=["Properties"])

_STATUS_TO_HTTP = {
    EnrichPropertyStatus.NOT_FOUND: 404,
    EnrichPropertyStatus.NO_RAW_PAYLOAD: 409,
    EnrichPropertyStatus.UNSUPPORTED_SOURCE: 409,
    EnrichPropertyStatus.SOURCE_BLOCKED: 503,
    EnrichPropertyStatus.SCRAPING_FAILED: 503,
}


def get_properties_service() -> GetPropertiesUseCase:
    raise NotImplementedError("Dependency injected at app creation")


def get_enrichment_service() -> EnrichPropertyUseCase:
    raise NotImplementedError("Dependency injected at app creation")


@router.get("", response_model=list[PropertySummaryResponseSchema])
async def list_properties(
    service: Annotated[GetPropertiesUseCase, Depends(get_properties_service)],
    city: str | None = Query(None, description="Filter by exact city name"),
    postal_codes: Annotated[
        list[str] | None, Query(description="Filter by French postal codes (repeatable)")
    ] = None,
    min_price: float | None = Query(None, ge=0),
    max_price: float | None = Query(None, ge=0),
    min_surface: float | None = Query(None, ge=0),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> list[PropertySummaryResponseSchema]:
    """Retrieve properties with filtering options."""
    entities = await service.list_properties(
        city=city,
        postal_codes=postal_codes,
        min_price=min_price,
        max_price=max_price,
        min_surface=min_surface,
        limit=limit,
        offset=offset,
    )
    return [PropertySummaryResponseSchema.from_entity(e) for e in entities]


@router.get("/export/excel")
async def export_excel() -> FileResponse:
    """Download persistent Excel spreadsheet."""
    excel_path = Path("data/properties.xlsx")
    if not excel_path.exists():
        raise HTTPException(status_code=404, detail="No Excel data file found")
    return FileResponse(
        path=excel_path,
        filename="real_estate_properties.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@router.get("/{property_id}", response_model=PropertyDetailResponseSchema)
async def get_property_details(
    property_id: str,
    service: Annotated[GetPropertiesUseCase, Depends(get_properties_service)],
) -> PropertyDetailResponseSchema:
    """Fetch single property by internal or external ID."""
    entity = await service.get_by_id(property_id)
    if not entity:
        raise HTTPException(status_code=404, detail=f"Property {property_id} not found")
    return PropertyDetailResponseSchema.from_entity(entity)


@router.post("/{property_id}/enrich", response_model=PropertyDetailResponseSchema)
async def enrich_property(
    property_id: str,
    service: Annotated[EnrichPropertyUseCase, Depends(get_enrichment_service)],
) -> PropertyDetailResponseSchema:
    """Fetch and merge the portal detail page for one persisted property."""
    result = await service.execute(property_id)
    status_code = _STATUS_TO_HTTP.get(result.status)
    if status_code is not None:
        raise HTTPException(
            status_code=status_code,
            detail=f"Enrichment {result.status.value.lower().replace('_', ' ')} "
            f"for property {property_id}",
        )
    if result.property is None:
        raise HTTPException(status_code=404, detail=f"Property {property_id} not found")
    return PropertyDetailResponseSchema.from_entity(result.property)
