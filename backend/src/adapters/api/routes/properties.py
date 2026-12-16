"""FastAPI routes for querying and exporting properties."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse

from backend.src.adapters.api.schemas import PropertyResponseSchema
from backend.src.core.use_cases.get_properties import GetPropertiesUseCase

router = APIRouter(prefix="/api/properties", tags=["Properties"])


def get_properties_service() -> GetPropertiesUseCase:
    raise NotImplementedError("Dependency injected at app creation")


@router.get("", response_model=list[PropertyResponseSchema])
async def list_properties(
    service: Annotated[GetPropertiesUseCase, Depends(get_properties_service)],
    city: str | None = Query(None, description="Filter by exact city name"),
    postal_codes: Annotated[
        list[str] | None, Query(description="Filter by French postal codes (repeatable)")
    ] = None,
    min_price: float | None = Query(None, ge=0),
    max_price: float | None = Query(None, ge=0),
    min_surface: float | None = Query(None, ge=0),
    deal_score: str | None = Query(None, description="Filter by DealScore"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> list[PropertyResponseSchema]:
    """Retrieve properties with filtering options."""
    entities = await service.list_properties(
        city=city,
        postal_codes=postal_codes,
        min_price=min_price,
        max_price=max_price,
        min_surface=min_surface,
        deal_score=deal_score,
        limit=limit,
        offset=offset,
    )
    return [PropertyResponseSchema.from_entity(e) for e in entities]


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


@router.get("/{property_id}", response_model=PropertyResponseSchema)
async def get_property_details(
    property_id: str,
    service: Annotated[GetPropertiesUseCase, Depends(get_properties_service)],
) -> PropertyResponseSchema:
    """Fetch single property by ID."""
    entity = await service.get_by_id(property_id)
    if not entity:
        raise HTTPException(status_code=404, detail=f"Property {property_id} not found")
    return PropertyResponseSchema.from_entity(entity)
