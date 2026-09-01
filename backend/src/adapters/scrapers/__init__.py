"""Real estate portal scraper adapters."""

from backend.src.adapters.scrapers.bienici import BienIciAdapter
from backend.src.adapters.scrapers.logic_immo import LogicImmoAdapter
from backend.src.adapters.scrapers.pap import PapAdapter
from backend.src.adapters.scrapers.seloger import SeLogerAdapter

__all__ = [
    "BienIciAdapter",
    "LogicImmoAdapter",
    "PapAdapter",
    "SeLogerAdapter",
]
