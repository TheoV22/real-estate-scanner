"""CLI Runner for Real Estate Scanner."""

import asyncio

from backend.src.adapters.notifications.in_memory import InMemoryNotificationAdapter
from backend.src.adapters.scrapers.bienici import BienIciAdapter
from backend.src.adapters.storage.excel_repository import ExcelPropertyRepository
from backend.src.core.use_cases.evaluate_deal import EvaluateDealUseCase
from backend.src.core.use_cases.scan_listings import ScanFilter, ScanListingsUseCase


async def main() -> None:
    print("=" * 60)
    print("🏠 Real Estate Scanner — French Deal Finder & Evaluator")
    print("=" * 60)

    repo = ExcelPropertyRepository("data/properties.xlsx")
    scraper = BienIciAdapter()
    notifier = InMemoryNotificationAdapter()
    evaluator = EvaluateDealUseCase()
    scanner = ScanListingsUseCase([scraper], repo, evaluator, notifier)

    target_city = "Paris"
    print(f"[*] Scanning Bien'ici listings in {target_city}...")
    result = await scanner.execute(ScanFilter(city=target_city, limit=20))

    print("\n[+] Scan Complete:")
    print(f"    • Scanned:        {result.scanned_count}")
    print(f"    • Newly Persisted: {result.new_count}")
    print(f"    • Duplicates:     {result.duplicate_count}")
    print(f"    • High-Yield:     {result.high_yield_count}")
    print("    • Storage:        data/properties.xlsx\n")

    properties = await repo.list_properties(limit=10)
    print("Top Listings in Database:")
    print("-" * 60)
    for p in properties:
        val_str = ""
        if p.valuation:
            val_str = f"| Yield: {p.valuation.estimated_gross_yield}% | {p.valuation.deal_score}"
        price_str = f"{p.price.amount:,.0f} € ({p.price_per_sqm} €/m²)"
        print(f"• [{p.city}] {p.title[:30]:<30} | {price_str:<25} {val_str}")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
