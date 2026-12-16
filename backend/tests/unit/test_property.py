from datetime import UTC, datetime

from backend.src.core.entities.property import DealScore, PropertyEntity, ValuationEntity
from backend.src.core.entities.value_objects import EnergyGrade, Price, PropertyType, SurfaceArea


def test_property_entity_computes_price_per_sqm():
    prop = PropertyEntity(
        id="prop-123",
        source="bienici",
        external_id="ext-456",
        title="Appartement lumineux 3 pièces",
        property_type=PropertyType.APARTMENT,
        price=Price(300000.0),
        surface=SurfaceArea(60.0),
        rooms=3,
        bedrooms=2,
        city="Lyon",
        postal_code="69003",
        url="https://www.bienici.com/annonce/ext-456",
        energy_grade=EnergyGrade.C,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    assert prop.price_per_sqm == 5000.0


def test_valuation_entity_evaluation():
    val = ValuationEntity(
        estimated_market_price_per_sqm=5500.0,
        estimated_gross_yield=5.2,
        deal_score=DealScore.HIGH_YIELD,
        discount_percentage=9.09,
    )
    assert val.deal_score == DealScore.HIGH_YIELD
    assert val.estimated_gross_yield == 5.2
    assert val.is_attractive is True


def test_property_entity_standardized_contract_fields():
    from backend.src.core.entities.value_objects import BuildingCondition, ContactType, GHGGrade

    prop = PropertyEntity(
        id="prop-ml-1",
        source="pap",
        external_id="pap-999",
        title="Appartement à rénover Paris 10",
        property_type=PropertyType.APARTMENT,
        price=Price(200000.0),
        surface=SurfaceArea(40.0),
        city="Paris",
        postal_code="75010",
        department="75",
        district=10,
        url="https://www.pap.fr/annonces/rpap-999",
        rooms=2,
        bedrooms=1,
        bathrooms=1,
        floor=2,
        has_elevator=False,
        charges_monthly=100.0,
        property_tax_annual=600.0,
        contact_type=ContactType.PRIVATE,
        building_condition=BuildingCondition.TO_RENOVATE,
        energy_grade=EnergyGrade.F,
        energy_consumption=350.0,
        ghg_grade=GHGGrade.E,
        ghg_emission=45.0,
        has_renovation_potential=True,
        features=["cellar", "renovation_potential"],
        extra_attributes={"raw_portal": "pap"},
    )

    assert prop.is_private_seller is True
    assert prop.annual_charges == 1200.0
    assert prop.has_renovation_potential is True
    assert prop.department == "75"
    assert prop.district == 10
    assert "renovation_potential" in prop.features
    assert prop.extra_attributes["raw_portal"] == "pap"


def test_property_entity_contract_defaults():
    prop = PropertyEntity(
        id="bienici-100",
        source="bienici",
        external_id="100",
        title="Studio Lille Centre",
        property_type=PropertyType.APARTMENT,
        price=Price(120000.0),
        surface=SurfaceArea(30.0),
        city="Lille",
        postal_code="59000",
        url="https://www.bienici.com/annonce/100",
    )

    assert prop.schema_version == "1.0.0"
    assert prop.price_per_sqm == 4000.0
    assert prop.is_private_seller is False
    assert prop.annual_charges is None
    assert prop.is_thermal_sieve is False
    assert prop.is_ground_floor is False
    assert prop.is_top_floor is False
    assert prop.photos_count == 0
    assert prop.is_coprop is None
    assert prop.coprop_lots_count is None
    assert prop.coprop_occupied_lots_count is None
    assert prop.coprop_annual_charges is None
    assert prop.coprop_charges_per_lot is None
    assert prop.coprop_has_procedure is None
    assert prop.has_renovation_potential is False
    assert prop.is_entire_building is False
    assert prop.is_subdividable is False
    assert prop.keywords_detected == []
    assert prop.extra_attributes == {}


def test_property_entity_contract_full_ml_features():
    from backend.src.core.entities.value_objects import (
        BuildingCondition,
        ContactType,
        Coordinates,
        GHGGrade,
        HeatingType,
    )

    coords = Coordinates(latitude=50.6292, longitude=3.0573)
    created = datetime(2026, 3, 1, 10, 0, 0, tzinfo=UTC)

    prop = PropertyEntity(
        id="seloger-5901",
        source="seloger",
        external_id="5901",
        title="Immeuble de rapport Lille Wazemmes - 4 lots",
        property_type=PropertyType.BUILDING,
        price=Price(450000.0),
        surface=SurfaceArea(180.0),
        carrez_surface=175.5,
        land_surface=120.0,
        city="Lille",
        postal_code="59000",
        department="59",
        region="Hauts-de-France",
        neighborhood="Wazemmes",
        insee_code="59350",
        coordinates=coords,
        url="https://www.seloger.com/annonces/achat/5901.htm",
        rooms=8,
        bedrooms=5,
        bathrooms=4,
        toilets=4,
        floor=0,
        total_floors=3,
        has_elevator=False,
        construction_year=1930,
        building_condition=BuildingCondition.TO_RENOVATE,
        charges_monthly=150.0,
        property_tax_annual=1800.0,
        estimated_rent_monthly=3200.0,
        estimated_gross_yield=8.53,
        contact_type=ContactType.PRIVATE,
        energy_grade=EnergyGrade.F,
        energy_consumption=360.0,
        ghg_grade=GHGGrade.E,
        ghg_emission=48.0,
        heating_type=HeatingType.INDIVIDUAL_GAS,
        exposure="SUD",
        is_coprop=True,
        coprop_lots_count=4,
        coprop_occupied_lots_count=3,
        coprop_annual_charges=1800.0,
        coprop_charges_per_lot=450.0,
        coprop_has_procedure=False,
        has_renovation_potential=True,
        is_entire_building=True,
        is_subdividable=True,
        keywords_detected=["immeuble de rapport", "rentabilité", "travaux"],
        features=["renovation_potential"],
        images=["https://img.seloger.com/1.jpg", "https://img.seloger.com/2.jpg"],
        description="Immeuble de rapport composé de 4 lots, travaux de rénovation à prévoir.",
        valuation=ValuationEntity(
            estimated_market_price_per_sqm=3000.0,
            estimated_gross_yield=8.53,
            deal_score=DealScore.HIGH_YIELD,
            discount_percentage=16.6,
        ),
        created_at=created,
        scanned_at=created,
    )

    # Invariants & computed properties
    assert prop.price_per_sqm == 2500.0
    assert prop.is_private_seller is True
    assert prop.annual_charges == 1800.0
    assert prop.is_thermal_sieve is True
    assert prop.is_ground_floor is True
    assert prop.is_top_floor is False
    assert prop.photos_count == 2

    # ML tabular feature dictionary
    ml_feats = prop.to_ml_features()
    assert isinstance(ml_feats, dict)
    assert ml_feats["price"] == 450000.0
    assert ml_feats["surface"] == 180.0
    assert ml_feats["price_per_sqm"] == 2500.0
    assert ml_feats["property_type"] == "building"
    assert ml_feats["is_thermal_sieve"] is True
    assert ml_feats["has_renovation_potential"] is True
    assert ml_feats["is_entire_building"] is True
    assert ml_feats["is_subdividable"] is True
    assert ml_feats["is_private_seller"] is True
    assert ml_feats["coprop_lots_count"] == 4
    assert ml_feats["energy_grade"] == "F"
    assert ml_feats["city"] == "Lille"
    assert ml_feats["department"] == "59"
    assert ml_feats["latitude"] == 50.6292
    assert ml_feats["longitude"] == 3.0573
    assert ml_feats["estimated_gross_yield"] == 8.53

    # Serialization
    prop_dict = prop.to_dict()
    assert prop_dict["schema_version"] == "1.0.0"
    assert prop_dict["source"] == "seloger"
    assert prop_dict["is_entire_building"] is True
    assert len(prop_dict["images"]) == 2


def test_standardization_and_cleaning_helpers():
    from backend.src.adapters.scrapers.normalization import (
        clean_html_text,
        detect_investment_keywords,
        detect_renovation_potential,
        extract_coprop_details,
        standardize_city,
        standardize_postal_code,
    )

    # Text and HTML cleaning
    raw_html = "<p>Superbe appartement <b>Lille</b> &amp; très lumineux.<br></p>"
    assert clean_html_text(raw_html) == "Superbe appartement Lille &amp; très lumineux."

    # City and postal code standardization
    assert standardize_city(" lille - 10ème arrondissement ") == "Lille"
    assert standardize_postal_code("59000-Lille") == "59000"
    assert standardize_postal_code(None) == ""

    # Renovation detection
    text_reno = "Bel appartement avec travaux de rénovation et gros potentiel."
    assert detect_renovation_potential(text_reno) is True

    # Investment keywords detection
    text_invest = "Immeuble de rapport à Lille, forte rentabilité pour colocation."
    keywords = detect_investment_keywords(text_invest)
    assert "immeuble de rapport" in keywords
    assert "rentabilité" in keywords
    assert "colocation" in keywords

    # Coprop text parsing
    coprop_text = (
        "Dans une copropriété de 12 lots. Charges annuelles de 1200 €. Aucune procédure en cours."
    )
    details = extract_coprop_details(coprop_text)
    assert details["is_coprop"] is True
    assert details["coprop_lots_count"] == 12
    assert details["coprop_annual_charges"] == 1200.0
    assert details["coprop_has_procedure"] is False
