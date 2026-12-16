"""Real estate portal scraper adapters."""

from backend.src.adapters.scrapers.bienici import BienIciAdapter
from backend.src.adapters.scrapers.notaires import NotairesAdapter
from backend.src.adapters.scrapers.paruvendu import ParuVenduAdapter

__all__ = [
    "BienIciAdapter",
    "NotairesAdapter",
    "ParuVenduAdapter",
]
