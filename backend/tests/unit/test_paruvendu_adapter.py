import httpx
import pytest

from backend.src.adapters.scrapers.paruvendu import ParuVenduAdapter
from backend.src.core.entities.value_objects import ContactType, EnergyGrade, PropertyType
from backend.src.core.use_cases.scan_listings import ScanFilter

PHOTO1 = (
    "https://img.paruvendu.fr/media_ext/_https_/example/photo1.jpg?func=crop&w=320&gravity=auto"
)
PHOTO2 = (
    "https://img.paruvendu.fr/media_ext/_https_/example/photo2.jpg?func=crop&w=320&gravity=auto"
)
PHOTO2_HTML = PHOTO2.replace("&", "&amp;")
CARD_URL_DATA = (
    "aHR0cHM6Ly93d3cucGFydXZlbmR1LmZyL2ltbW9iaWxpZXIvdmVudGUv"
    "YXBwYXJ0ZW1lbnQvMTI5MDMxMDkyOEExS0lWSEFQMDAw"
)
HOUSE_URL_DATA = (
    "aHR0cHM6Ly93d3cucGFydXZlbmR1LmZyL3QvdmVudGUvbGlsbGUtNTkwMDAvMTI5ODY4OTMyN0ExS0lWSE1OMDAw"
)

SAMPLE_CARD = f"""
<div class="blocAnnonce" data-id="1290310928">
  <div class="flex sm:block gap-4">
    <a href="/immobilier/vente/appartement/1290310928A1KIVHAP000"
       title=" Appartement - 4 pièce(s) - 97 m²">
      <div class="blocMedia">
        <img src="https://img.paruvendu.fr/_static_/placeholder.png" alt="Appartement" />
        <script>
          const imageElement = document.getElementById('firstImg');
          imageElement.src = '{PHOTO1}';
        </script>
        <img src="{PHOTO2_HTML}" />
      </div>
    </a>
    <div class="flex-1 overflow-hidden">
      <div class="encoded-lnk" data-o="{CARD_URL_DATA}">
        389 000 €
      </div>
      <div class="flex flex-col my-1 gap-1">
        <h3 class="text-base">
          <a href="/immobilier/vente/appartement/1290310928A1KIVHAP000"
             title=" Appartement - 4 pièce(s) - 97 m²">
            <span>Appartement 97 m<sup>2</sup> Lille (59)</span>
          </a>
        </h3>
        <div class="flex flex-wrap gap-x-3">
          <li class="text-xs">4 pièces</li>
          <span class="text-xs">3 chambres</span>
          <span class="NoteEnerg_D">D</span>
          <div id="conso-emission-1290310928">
            <span>247</span><span>kWh/m².an</span>
            <span>8</span><span>kg CO2/m².an</span>
          </div>
        </div>
        <a href="/immobilier/vente/appartement/1290310928A1KIVHAP000">
          <p class="text-sm text-justify line-clamp-5">
            À Lille, bel appartement duplex de 102m² au sol, proche commerces et transports.
            Idéal investisseur, travaux à prévoir.
          </p>
        </a>
      </div>
    </div>
  </div>
  <div class="flex justify-between">
    <a href="https://www.paruvendu.fr/immobilier/pro/citya-descampiaux-centre-lille-59-160879/">
      Citya Descampiaux Centre
    </a>
    <p class="text-xs"><img alt="Date dernière mise à jour" />16/12/2026</p>
  </div>
</div>
"""

PRIVATE_HOUSE_CARD = f"""
<div class="blocAnnonce" data-id="1298689327">
  <a href="https://www.paruvendu.fr/t/vente/lille-59000/1298689327A1KIVHMN000"
     title=" Maison - 6 pièce(s) - 104 m²">
    <div class="encoded-lnk" data-o="{HOUSE_URL_DATA}">
      315 000 € *
    </div>
    <h3><span>Maison 104 m<sup>2</sup> Lille (59)</span></h3>
    <div><li>6 pièces</li><span>3 chambres</span><span class="NoteEnerg_E">E</span></div>
    <p class="text-sm text-justify">MAISON CHU LILLE 59000 - F4 semi individuelle, particulier.</p>
  </a>
  <p class="text-xs">15/12/2026</p>
</div>
"""


def test_paruvendu_parse_listing_page_maps_card_fields():
    adapter = ParuVenduAdapter()
    properties = adapter.parse_listing_page(f"<html><body>{SAMPLE_CARD}</body></html>", "59000")

    assert len(properties) == 1
    prop = properties[0]
    assert prop.external_id == "1290310928"
    assert prop.source == "paruvendu"
    assert prop.property_type == PropertyType.APARTMENT
    assert prop.price.amount == 389000.0
    assert prop.surface.square_meters == 97.0
    assert prop.city == "Lille"
    assert prop.postal_code == "59000"
    assert prop.department == "59"
    assert prop.rooms == 4
    assert prop.bedrooms == 3
    assert prop.energy_grade == EnergyGrade.D
    assert prop.energy_consumption == 247.0
    assert prop.contact_type == ContactType.AGENCY
    assert prop.published_at is not None
    assert prop.description.startswith("À Lille, bel appartement")
    assert prop.has_renovation_potential is True
    assert "renovation_potential" in prop.features
    assert "idéal investisseur" in prop.keywords_detected
    assert prop.images == [PHOTO1, PHOTO2]
    assert prop.url == "https://www.paruvendu.fr/immobilier/vente/appartement/1290310928A1KIVHAP000"


def test_paruvendu_parse_listing_page_handles_private_house_and_absolute_url():
    adapter = ParuVenduAdapter()
    properties = adapter.parse_listing_page(
        f"<html><body>{PRIVATE_HOUSE_CARD}</body></html>", "59000"
    )

    assert len(properties) == 1
    prop = properties[0]
    assert prop.property_type == PropertyType.HOUSE
    assert prop.price.amount == 315000.0
    assert prop.rooms == 6
    assert prop.bedrooms == 3
    assert prop.contact_type == ContactType.PRIVATE
    assert prop.is_private_seller is True
    assert prop.url == "https://www.paruvendu.fr/t/vente/lille-59000/1298689327A1KIVHMN000"


def test_paruvendu_skips_cards_with_missing_or_invalid_fields():
    adapter = ParuVenduAdapter()
    bad_card = """
    <div class="blocAnnonce" data-id="bad">
      <h3><span>Appartement 97 m<sup>2</sup> Lille (59)</span></h3>
      <div class="encoded-lnk">Prix sur demande</div>
    </div>
    """

    assert adapter.parse_listing_page(f"<html>{bad_card}</html>", "59000") == []


def test_paruvendu_skips_cards_from_another_department():
    adapter = ParuVenduAdapter()
    wrong_dept = SAMPLE_CARD.replace("Lille (59)", "Paris (75)")

    assert adapter.parse_listing_page(f"<html>{wrong_dept}</html>", "59000") == []


@pytest.mark.asyncio
async def test_paruvendu_fetch_uses_exact_postal_code_and_respects_limit(monkeypatch):
    calls: list[dict[str, object]] = []

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None, **kwargs):
            calls.append({"url": str(url), "params": params or {}})
            return httpx.Response(200, text=f"<html><body>{SAMPLE_CARD}</body></html>")

    monkeypatch.setattr(httpx, "AsyncClient", _FakeClient)
    adapter = ParuVenduAdapter()
    listings = await adapter.fetch_listings(
        ScanFilter(
            postal_codes=("59000",),
            property_type="apartment",
            max_price=500000.0,
            min_surface=50.0,
            limit=5,
        )
    )

    assert [listing.external_id for listing in listings] == ["1290310928"]
    assert len(calls) == 1
    assert calls[0]["url"] == "https://www.paruvendu.fr/immobilier/vente/appartement/"
    assert calls[0]["params"] == {"lo": "59000"}


@pytest.mark.asyncio
async def test_paruvendu_fetch_without_postal_code_returns_no_listings(monkeypatch):
    class _UnexpectedClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, *args, **kwargs):
            raise AssertionError("No HTTP request expected for city-only filters")

    monkeypatch.setattr(httpx, "AsyncClient", _UnexpectedClient)
    adapter = ParuVenduAdapter()

    assert await adapter.fetch_listings(ScanFilter(city="Lille")) == []
