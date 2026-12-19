"""CLI runner for the resumable detail-page enrichment pass."""

import argparse
import asyncio
from datetime import timedelta
from pathlib import Path

from backend.src.adapters.scrapers.bienici import BienIciAdapter
from backend.src.adapters.scrapers.notaires import NotairesAdapter
from backend.src.adapters.scrapers.paruvendu import ParuVenduAdapter
from backend.src.adapters.storage.excel_repository import ExcelPropertyRepository
from backend.src.adapters.storage.jsonl_raw_repository import JsonlRawListingRepository
from backend.src.core.use_cases.enrich_listings import EnrichListingsUseCase
from backend.src.core.use_cases.scan_listings import ScanFilter


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Enrich persisted listings from detail pages")
    parser.add_argument("--excel", default="data/properties.xlsx")
    parser.add_argument("--raw-dir", default="data/raw")
    parser.add_argument("--city", default="Lille")
    parser.add_argument("--postal-codes", default="59000,59800")
    parser.add_argument("--batch-limit", type=int, default=20)
    parser.add_argument("--ttl-days", type=int, default=7)
    return parser.parse_args()


async def main() -> None:
    args = _parse_args()
    postal_codes = tuple(code.strip() for code in args.postal_codes.split(",") if code.strip())
    sources = [BienIciAdapter(), ParuVenduAdapter(), NotairesAdapter()]
    use_case = EnrichListingsUseCase(
        sources,
        ExcelPropertyRepository(Path(args.excel)),
        JsonlRawListingRepository(Path(args.raw_dir)),
        ttl=timedelta(days=args.ttl_days),
        batch_limit=args.batch_limit,
    )
    result = await use_case.execute(
        ScanFilter(city=args.city, postal_codes=postal_codes),
        batch_limit=args.batch_limit,
    )
    print("Detail enrichment complete:")
    print(f"  • Enriched:        {result.enriched_count}")
    print(f"  • Skipped fresh:   {result.skipped_fresh_count}")
    print(f"  • Failures:        {result.failed_count}")
    if result.blocked_sources:
        print(f"  • Blocked sources: {', '.join(result.blocked_sources)}")


if __name__ == "__main__":
    asyncio.run(main())
