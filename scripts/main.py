"""CLI Runner for Real Estate Scanner."""

import asyncio

from backend.src.adapters.notifications.in_memory import InMemoryNotificationAdapter
from backend.src.adapters.scrapers.bienici import BienIciAdapter
from backend.src.adapters.scrapers.notaires import NotairesAdapter
from backend.src.adapters.scrapers.paruvendu import ParuVenduAdapter
from backend.src.adapters.storage.excel_repository import ExcelPropertyRepository
from backend.src.adapters.storage.jsonl_raw_repository import JsonlRawListingRepository
from backend.src.core.use_cases.evaluate_deal import EvaluateDealUseCase
from backend.src.core.use_cases.scan_listings import ScanFilter, ScanListingsUseCase


async def main() -> None:
    print("=" * 70)
    print("🏠 Real Estate Scanner — Multi-Source French Deal Finder & Evaluator")
    print("=" * 70)

    repo = ExcelPropertyRepository("data/properties.xlsx")
    scrapers = [
        BienIciAdapter(),
        ParuVenduAdapter(),
        NotairesAdapter(),
    ]
    notifier = InMemoryNotificationAdapter()
    evaluator = EvaluateDealUseCase()
    raw_repo = JsonlRawListingRepository("data/raw")
    scanner = ScanListingsUseCase(scrapers, repo, evaluator, notifier, raw_repository=raw_repo)

    target_city = "Lille"
    target_postal_codes = ("59000", "59800")
    postal_label = ", ".join(target_postal_codes)
    print(
        f"[*] Scanning French portals (Bien'ici, ParuVendu, Notaires)"
        f" in {target_city} ({postal_label})..."
    )
    result = await scanner.execute(
        ScanFilter(city=target_city, postal_codes=target_postal_codes, limit=20)
    )

    print("\n[+] Scan Complete:")
    print(f"    • Scanned:        {result.scanned_count}")
    print(f"    • Newly Persisted: {result.new_count}")
    print(f"    • Duplicates:     {result.duplicate_count}")
    print(f"    • High-Yield:     {result.high_yield_count}")
    print("    • Storage:        data/properties.xlsx\n")

    properties = await repo.list_properties(postal_codes=target_postal_codes, limit=10)
    print("Top Standardized Listings in Database:")
    print("-" * 70)
    for p in properties:
        val_str = ""
        if p.valuation:
            val_str = f"| Yield: {p.valuation.estimated_gross_yield}% | {p.valuation.deal_score}"
        price_str = f"{p.price.amount:,.0f} € ({p.price_per_sqm} €/m²)"
        seller = "[Direct]" if p.is_private_seller else f"[{p.source.upper()}]"
        reno_str = "🔨 Renov" if p.has_renovation_potential else ""
        row = f"• {seller:<12} [{p.city}] {p.title[:25]:<25} | {price_str:<22} {val_str} {reno_str}"
        print(row)
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
