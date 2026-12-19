import httpx
import pytest

from backend.src.adapters.scrapers.paruvendu import ParuVenduAdapter
from backend.src.core.entities.raw_listing import RawListing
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


def test_paruvendu_parse_raw_listing_page_preserves_every_card_field():
    adapter = ParuVenduAdapter()
    raw_listings = adapter.parse_raw_listing_page(
        f"<html><body>{SAMPLE_CARD}</body></html>", "59000"
    )

    assert len(raw_listings) == 1
    raw = raw_listings[0]
    assert raw.source == "paruvendu"
    assert raw.external_id == "1290310928"
    assert raw.url == "https://www.paruvendu.fr/immobilier/vente/appartement/1290310928A1KIVHAP000"
    assert raw.payload["card_id"] == "1290310928"
    assert raw.payload["price"] == 389000.0
    assert raw.payload["surface"] == 97.0
    assert raw.payload["data_attributes"]["data-id"] == "1290310928"
    assert raw.payload["card_html"].startswith("<div")
    assert raw.payload["card_text"]
    assert raw.payload["anchors"]
    assert raw.payload["energy_grade"] == "D"
    assert raw.payload["energy_consumption"] == 247.0


def test_paruvendu_map_raw_listing_builds_entity_from_payload():
    adapter = ParuVenduAdapter()
    raw = adapter.parse_raw_listing_page(f"<html><body>{SAMPLE_CARD}</body></html>", "59000")[0]

    prop = adapter.map_raw_listing(raw)

    assert prop is not None
    assert prop.external_id == "1290310928"
    assert prop.price.amount == 389000.0
    assert prop.surface.square_meters == 97.0


def test_paruvendu_map_raw_listing_ignores_other_sources():
    adapter = ParuVenduAdapter()
    raw = RawListing(source="bienici", external_id="ad-1", payload={})

    assert adapter.map_raw_listing(raw) is None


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


DETAIL_HTML = """
<html><body>
  <h1>Appartement T3 56 m² avec cave à Lille</h1>
  <div id="txtAnnonceTrunc">
    Profitez d'un appartement de type 3 en dernier étage avec balcon et vue dégagée.
    Chauffage électrique individuel, travaux à prévoir.
  </div>
  <ul>
    <li><span class="uppercase">Nombre de pièces</span><span>3 pièces</span></li>
    <li><span class="uppercase">Surface</span><span>56m2 environ</span></li>
    <li><span class="uppercase">Nombre de chambres</span><span>2 chambres</span></li>
    <li><span class="uppercase">Général</span><span>Etage : 4</span></li>
    <li><span class="uppercase">Annexes</span><span>Cave</span></li>
    <li><span class="uppercase">Balcon / Terrasse</span></li>
    <li><span class="uppercase">Réf. annonce</span><span>ParuVendu 830039679374</span></li>
    <li><span class="uppercase">Mise à jour</span><span>19/12/2026 à 14:57</span></li>
  </ul>
  <div class="DPE_greyPadd">
    <div class="DPE_consEnerNote NoteEnerg_F">F</div>
    <div class="DPE_consEnerTxt">Classe Énergie <span>405 kWh/m² an</span></div>
    <div class="DPE_effSerreNote NoteGES2022_C">C</div>
    <div class="DPE_effSerreTxt">9 kg CO2/m² an</div>
    <p>Fait le : 15/01/2024</p>
  </div>
  <p>Honoraires à la charge du Vendeur</p>
  <p>Bien En copropriété : oui</p>
  <p>Nombre de lots de la copropriété : 60</p>
  <p>Montant moyen des Charges annuelles : 1200 €</p>
  <p>Procédure sur le Syndicat des copropriétaires : non</p>
  <a href="/immobilier/pro/agence-test/">Mon Agence Lille</a>
  <div id="detail_contactvend_mail" class="fcbx_contactAnnonceur_Pro">Envoyer un message</div>
  <img src="https://img.paruvendu.fr/media_ext/_https_/example/photo-detail.jpg?func=crop&w=1000" />
</body></html>
"""


def test_paruvendu_parse_detail_html_extracts_structured_investment_data():
    adapter = ParuVenduAdapter()
    detail = adapter.parse_detail_html(DETAIL_HTML)

    assert detail["reference"] == "830039679374"
    assert detail["description"].startswith("Profitez d'un appartement")
    assert detail["updated_at"] == "2026-12-19T14:57:00+00:00"
    assert detail["fees_charged_to"] == "Vendeur"
    assert detail["copro"] == {
        "is_coprop": True,
        "lots_count": 60,
        "annual_charges": 1200.0,
        "has_procedure": False,
        "procedure_details": None,
    }
    chars = detail["characteristics"]
    assert chars["rooms"] == 3
    assert chars["bedrooms"] == 2
    assert chars["surface"] == 56.0
    assert chars["floor"] == 4
    assert chars["has_balcony"] is True
    assert chars["has_cellar"] is True
    assert detail["energy"] == {
        "grade": "F",
        "consumption": 405.0,
        "ghg_grade": "C",
        "ghg_emission": 9.0,
        "dpe_date": "2024-01-15",
    }
    assert detail["contact"]["agency_name"] == "Mon Agence Lille"
    assert detail["contact"]["seller_type"] == "agency"
    assert detail["contact"]["has_email"] is True
    assert detail["images"] == [
        "https://img.paruvendu.fr/media_ext/_https_/example/photo-detail.jpg?func=crop&w=1000"
    ]


def test_paruvendu_apply_detail_merges_investment_into_entity():
    from datetime import UTC, datetime

    adapter = ParuVenduAdapter()
    entity = adapter.parse_listing_page(f"<html><body>{SAMPLE_CARD}</body></html>", "59000")[0]
    raw = adapter.parse_raw_listing_page(f"<html><body>{SAMPLE_CARD}</body></html>", "59000")[0]
    fetched_at = datetime(2026, 12, 19, 15, 0, tzinfo=UTC)
    detailed = raw.with_detail(adapter.parse_detail_html(DETAIL_HTML), fetched_at=fetched_at)

    enriched = adapter.apply_detail(detailed, entity)

    assert enriched.investment.detail_fetched_at == fetched_at
    assert enriched.investment.reference == "830039679374"
    assert enriched.investment.is_coprop is True
    assert enriched.investment.coprop_lots_count == 60
    assert enriched.investment.coprop_annual_charges == 1200.0
    assert enriched.investment.charges_monthly == 100.0
    assert enriched.investment.coprop_has_procedure is False
    assert enriched.investment.fees_charged_to == "seller"
    assert enriched.investment.energy_grade == EnergyGrade.F
    assert enriched.investment.energy_consumption == 405.0
    assert enriched.investment.ghg_emission == 9.0
    assert enriched.investment.dpe_date == "2024-01-15"
    assert enriched.investment.seller_type == "agency"
    assert enriched.investment.agency_name == "Mon Agence Lille"
    assert enriched.investment.has_balcony is True
    assert enriched.investment.has_cellar is True
    assert enriched.coprop_lots_count == 60
    assert enriched.charges_monthly == 100.0
    assert enriched.is_coprop is True
    assert enriched.has_renovation_potential is True
    assert "photo-detail.jpg" in enriched.images[0]


@pytest.mark.asyncio
async def test_paruvendu_fetch_detail_raises_portal_blocked_on_captcha(monkeypatch):
    from backend.src.core.errors import PortalBlockedError

    class _CaptchaClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, **kwargs):
            return httpx.Response(
                200, text="<html><title>Veuillez compléter le captcha</title></html>"
            )

    monkeypatch.setattr(httpx, "AsyncClient", _CaptchaClient)
    adapter = ParuVenduAdapter()
    raw = adapter.parse_raw_listing_page(f"<html><body>{SAMPLE_CARD}</body></html>", "59000")[0]

    with pytest.raises(PortalBlockedError):
        await adapter.fetch_detail(raw)
