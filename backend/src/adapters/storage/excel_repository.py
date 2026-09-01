"""Excel storage adapter implementing PropertyRepositoryPort."""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.worksheet import Worksheet

from backend.src.core.entities.property import DealScore, PropertyEntity, ValuationEntity
from backend.src.core.entities.value_objects import (
    EnergyGrade,
    Price,
    PropertyType,
    SurfaceArea,
)

EXCEL_COLUMNS = [
    "id",
    "source",
    "external_id",
    "title",
    "property_type",
    "price_eur",
    "surface_sqm",
    "price_per_sqm",
    "city",
    "postal_code",
    "rooms",
    "bedrooms",
    "energy_grade",
    "est_market_price_sqm",
    "est_gross_yield_pct",
    "discount_pct",
    "deal_score",
    "url",
    "created_at",
    "description",
]


class ExcelPropertyRepository:
    """Local persistent Excel storage for property entities using openpyxl."""

    def __init__(self, file_path: str | Path = "data/properties.xlsx") -> None:
        self._file_path = Path(file_path)
        self._ensure_file_initialized()

    def _ensure_file_initialized(self) -> None:
        if not self._file_path.exists():
            self._file_path.parent.mkdir(parents=True, exist_ok=True)
            wb = openpyxl.Workbook()
            ws = wb.active
            if ws:
                ws.title = "Properties"
                ws.append(EXCEL_COLUMNS)
                self._style_header(ws)
            wb.save(self._file_path)

    def _style_header(self, ws: Worksheet) -> None:
        header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        for col_idx in range(1, len(EXCEL_COLUMNS) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")

    async def get_existing_ids(self) -> set[str]:
        if not self._file_path.exists():
            return set()
        wb = openpyxl.load_workbook(self._file_path, read_only=True)
        ws = wb.active
        if not ws:
            return set()
        existing = set()
        for row in ws.iter_rows(min_row=2, values_only=True):
            if row and len(row) > 2 and row[2]:
                existing.add(str(row[2]))
        wb.close()
        return existing

    async def save_properties(self, properties: list[PropertyEntity]) -> int:
        if not properties:
            return 0
        wb = openpyxl.load_workbook(self._file_path)
        ws = wb.active or wb.create_sheet("Properties")
        saved = 0
        for prop in properties:
            row_data = self._serialize_property(prop)
            ws.append(row_data)
            saved += 1
        wb.save(self._file_path)
        return saved

    async def list_properties(
        self,
        city: str | None = None,
        min_price: float | None = None,
        max_price: float | None = None,
        min_surface: float | None = None,
        deal_score: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[PropertyEntity]:
        all_props = await self._load_all_entities()
        filtered = [
            p
            for p in all_props
            if self._matches_filter(p, city, min_price, max_price, min_surface, deal_score)
        ]
        return filtered[offset : offset + limit]

    async def get_by_id(self, property_id: str) -> PropertyEntity | None:
        all_props = await self._load_all_entities()
        for p in all_props:
            if p.id == property_id or p.external_id == property_id:
                return p
        return None

    def _matches_filter(
        self,
        p: PropertyEntity,
        city: str | None,
        min_price: float | None,
        max_price: float | None,
        min_surface: float | None,
        deal_score: str | None,
    ) -> bool:
        if city and city.lower() not in p.city.lower():
            return False
        if min_price and p.price.amount < min_price:
            return False
        if max_price and p.price.amount > max_price:
            return False
        if min_surface and p.surface.square_meters < min_surface:
            return False
        if deal_score and p.valuation and p.valuation.deal_score.value != deal_score:
            return False
        return True

    async def _load_all_entities(self) -> list[PropertyEntity]:
        if not self._file_path.exists():
            return []
        wb = openpyxl.load_workbook(self._file_path, read_only=True)
        ws = wb.active
        if not ws:
            return []
        entities: list[PropertyEntity] = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            if row and row[0]:
                entity = self._deserialize_row(row)
                if entity:
                    entities.append(entity)
        wb.close()
        return entities

    def _serialize_property(self, p: PropertyEntity) -> list[Any]:
        val = p.valuation
        return [
            p.id,
            p.source,
            p.external_id,
            p.title,
            p.property_type.value,
            p.price.amount,
            p.surface.square_meters,
            p.price_per_sqm,
            p.city,
            p.postal_code,
            p.rooms or "",
            p.bedrooms or "",
            p.energy_grade.value,
            val.estimated_market_price_per_sqm if val else "",
            val.estimated_gross_yield if val else "",
            val.discount_percentage if val else "",
            val.deal_score.value if val else "",
            p.url,
            p.created_at.isoformat(),
            p.description,
        ]

    def _deserialize_row(self, row: tuple[Any, ...]) -> PropertyEntity | None:
        try:
            val = self._extract_valuation(row)
            created_at = (
                datetime.fromisoformat(str(row[18]))
                if len(row) > 18 and row[18]
                else datetime.now(UTC)
            )
            return PropertyEntity(
                id=str(row[0]),
                source=str(row[1]),
                external_id=str(row[2]),
                title=str(row[3]),
                property_type=PropertyType.from_string(str(row[4])),
                price=Price(float(row[5])),
                surface=SurfaceArea(float(row[6])),
                city=str(row[8]),
                postal_code=str(row[9]),
                rooms=int(row[10]) if row[10] not in ("", None) else None,
                bedrooms=int(row[11]) if row[11] not in ("", None) else None,
                energy_grade=EnergyGrade.from_string(str(row[12])),
                url=str(row[17]),
                created_at=created_at,
                description=str(row[19]) if len(row) > 19 and row[19] else "",
                valuation=val,
            )
        except Exception:
            return None

    def _extract_valuation(self, row: tuple[Any, ...]) -> ValuationEntity | None:
        if len(row) > 16 and row[13] != "" and row[13] is not None:
            return ValuationEntity(
                estimated_market_price_per_sqm=float(row[13]),
                estimated_gross_yield=float(row[14]) if row[14] != "" else 0.0,
                discount_percentage=float(row[15]) if row[15] != "" else 0.0,
                deal_score=DealScore(str(row[16])) if row[16] else DealScore.UNKNOWN,
            )
        return None
