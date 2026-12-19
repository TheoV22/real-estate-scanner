"""Excel storage adapter implementing PropertyRepositoryPort."""

import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.worksheet import Worksheet

from backend.src.core.entities.investment import InvestmentProfile
from backend.src.core.entities.property import DealScore, PropertyEntity, ValuationEntity
from backend.src.core.entities.value_objects import (
    ContactType,
    EnergyGrade,
    GHGGrade,
    Price,
    PropertyType,
    SurfaceArea,
    normalize_postal_code,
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
    "department",
    "rooms",
    "bedrooms",
    "bathrooms",
    "floor",
    "has_elevator",
    "charges_monthly",
    "property_tax_annual",
    "contact_type",
    "energy_grade",
    "energy_consumption_kwh",
    "ghg_grade",
    "ghg_emission_kg",
    "has_renovation_potential",
    "features",
    "est_market_price_sqm",
    "est_gross_yield_pct",
    "discount_pct",
    "deal_score",
    "url",
    "created_at",
    "description",
    "investment_json",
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

    async def update_properties(self, properties: list[PropertyEntity]) -> int:
        """Replace matching rows in place by external_id, preserving other listings."""
        if not properties or not self._file_path.exists():
            return 0
        wb = openpyxl.load_workbook(self._file_path)
        ws = wb.active
        if ws is None:
            wb.close()
            return 0
        header = [
            str(cell.value).strip().lower() if cell.value else ""
            for cell in next(ws.iter_rows(min_row=1, max_row=1))
        ]
        external_col = header.index("external_id") + 1 if "external_id" in header else 3
        row_by_external_id: dict[str, int] = {}
        for row_idx in range(2, ws.max_row + 1):
            value = ws.cell(row=row_idx, column=external_col).value
            if value is not None:
                row_by_external_id[str(value)] = row_idx
        updated = 0
        for prop in properties:
            target_row = row_by_external_id.get(prop.external_id)
            if target_row is None:
                continue
            row_data = self._serialize_property(prop)
            for col_idx, cell_value in enumerate(row_data, start=1):
                ws.cell(row=target_row, column=col_idx, value=cell_value)
            updated += 1
        if updated:
            wb.save(self._file_path)
        wb.close()
        return updated

    async def list_properties(
        self,
        city: str | None = None,
        postal_codes: Sequence[str] | None = None,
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
            if self._matches_filter(
                p, city, postal_codes, min_price, max_price, min_surface, deal_score
            )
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
        postal_codes: Sequence[str] | None,
        min_price: float | None,
        max_price: float | None,
        min_surface: float | None,
        deal_score: str | None,
    ) -> bool:
        if city and city.strip().lower() != p.city.strip().lower():
            return False
        if postal_codes:
            requested = {normalize_postal_code(code) for code in postal_codes} - {""}
            if requested and normalize_postal_code(p.postal_code) not in requested:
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
        rows = list(ws.iter_rows(values_only=True))
        wb.close()
        if len(rows) < 2:
            return []
        header = [str(col).strip().lower() if col else "" for col in rows[0]]
        for row in rows[1:]:
            if row and row[0]:
                entity = self._deserialize_row(row, header)
                if entity:
                    entities.append(entity)
        return entities

    def _serialize_property(self, p: PropertyEntity) -> list[Any]:
        val = p.valuation
        features_str = ",".join(p.features) if p.features else ""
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
            p.department or "",
            p.rooms or "",
            p.bedrooms or "",
            p.bathrooms or "",
            p.floor if p.floor is not None else "",
            p.has_elevator if p.has_elevator is not None else "",
            p.charges_monthly if p.charges_monthly is not None else "",
            p.property_tax_annual if p.property_tax_annual is not None else "",
            p.contact_type.value,
            p.energy_grade.value,
            p.energy_consumption if p.energy_consumption is not None else "",
            p.ghg_grade.value,
            p.ghg_emission if p.ghg_emission is not None else "",
            p.has_renovation_potential,
            features_str,
            val.estimated_market_price_per_sqm if val else "",
            val.estimated_gross_yield if val else "",
            val.discount_percentage if val else "",
            val.deal_score.value if val else "",
            p.url,
            p.created_at.isoformat(),
            p.description,
            json.dumps(p.investment.to_dict(), ensure_ascii=False, separators=(",", ":")),
        ]

    def _deserialize_row(
        self, row: tuple[Any, ...], header: list[str] | None = None
    ) -> PropertyEntity | None:
        try:
            col_map = {col: i for i, col in enumerate(header)} if header else {}

            def get_val(name: str, fallback_idx: int) -> Any:
                if name in col_map and col_map[name] < len(row):
                    return row[col_map[name]]
                return row[fallback_idx] if fallback_idx < len(row) else None

            p_id = str(get_val("id", 0))
            source = str(get_val("source", 1))
            ext_id = str(get_val("external_id", 2))
            title = str(get_val("title", 3))
            p_type_str = str(get_val("property_type", 4))
            price_val = float(get_val("price_eur", 5))
            surface_val = float(get_val("surface_sqm", 6))
            city = str(get_val("city", 8))
            postal_code = str(get_val("postal_code", 9))
            url = str(get_val("url", 29 if len(row) > 25 else 17))
            created_raw = get_val("created_at", 30 if len(row) > 25 else 18)
            desc_raw = get_val("description", 31 if len(row) > 25 else 19)

            created_at = (
                datetime.fromisoformat(str(created_raw))
                if created_raw not in ("", None)
                else datetime.now(UTC)
            )

            rooms_raw = get_val("rooms", 10 if len(row) < 25 else 11)
            bedrooms_raw = get_val("bedrooms", 11 if len(row) < 25 else 12)
            egrade_raw = get_val("energy_grade", 12 if len(row) < 25 else 19)

            val = self._extract_valuation(row, col_map)
            features_raw = str(get_val("features", 24) or "")
            features = [f.strip() for f in features_raw.split(",") if f.strip()]
            investment = self._extract_investment(get_val("investment_json", 32))

            return PropertyEntity(
                id=p_id,
                source=source,
                external_id=ext_id,
                title=title,
                property_type=PropertyType.from_string(p_type_str),
                price=Price(price_val),
                surface=SurfaceArea(surface_val),
                city=city,
                postal_code=postal_code,
                department=str(get_val("department", 10)) or None,
                rooms=int(rooms_raw) if rooms_raw not in ("", None) else None,
                bedrooms=int(bedrooms_raw) if bedrooms_raw not in ("", None) else None,
                bathrooms=(
                    int(get_val("bathrooms", 13))
                    if get_val("bathrooms", 13) not in ("", None)
                    else None
                ),
                floor=(
                    int(get_val("floor", 14)) if get_val("floor", 14) not in ("", None) else None
                ),
                has_elevator=(
                    bool(get_val("has_elevator", 15))
                    if get_val("has_elevator", 15) not in ("", None)
                    else None
                ),
                charges_monthly=(
                    float(get_val("charges_monthly", 16))
                    if get_val("charges_monthly", 16) not in ("", None)
                    else None
                ),
                property_tax_annual=(
                    float(get_val("property_tax_annual", 17))
                    if get_val("property_tax_annual", 17) not in ("", None)
                    else None
                ),
                contact_type=ContactType.from_string(str(get_val("contact_type", 18))),
                energy_grade=EnergyGrade.from_string(str(egrade_raw)),
                energy_consumption=(
                    float(get_val("energy_consumption_kwh", 20))
                    if get_val("energy_consumption_kwh", 20) not in ("", None)
                    else None
                ),
                ghg_grade=GHGGrade.from_string(str(get_val("ghg_grade", 21))),
                ghg_emission=(
                    float(get_val("ghg_emission_kg", 22))
                    if get_val("ghg_emission_kg", 22) not in ("", None)
                    else None
                ),
                has_renovation_potential=bool(get_val("has_renovation_potential", 23) is True),
                features=features,
                url=url,
                created_at=created_at,
                description=str(desc_raw) if desc_raw else "",
                valuation=val,
                investment=investment,
            )
        except Exception:
            return None

    @staticmethod
    def _extract_investment(raw: Any) -> InvestmentProfile:
        if not isinstance(raw, str) or not raw.strip():
            return InvestmentProfile()
        try:
            return InvestmentProfile.from_dict(json.loads(raw))
        except (ValueError, TypeError):
            return InvestmentProfile()

    def _extract_valuation(
        self, row: tuple[Any, ...], col_map: dict[str, int]
    ) -> ValuationEntity | None:
        try:
            m_price_idx = col_map.get("est_market_price_sqm", 25 if len(row) > 25 else 13)
            yield_idx = col_map.get("est_gross_yield_pct", 26 if len(row) > 25 else 14)
            disc_idx = col_map.get("discount_pct", 27 if len(row) > 25 else 15)
            score_idx = col_map.get("deal_score", 28 if len(row) > 25 else 16)

            if m_price_idx < len(row) and row[m_price_idx] != "" and row[m_price_idx] is not None:
                return ValuationEntity(
                    estimated_market_price_per_sqm=float(row[m_price_idx]),
                    estimated_gross_yield=(
                        float(row[yield_idx])
                        if yield_idx < len(row) and row[yield_idx] != ""
                        else 0.0
                    ),
                    discount_percentage=(
                        float(row[disc_idx]) if disc_idx < len(row) and row[disc_idx] != "" else 0.0
                    ),
                    deal_score=(
                        DealScore(str(row[score_idx]))
                        if score_idx < len(row) and row[score_idx]
                        else DealScore.UNKNOWN
                    ),
                )
        except Exception:
            return None
        return None
