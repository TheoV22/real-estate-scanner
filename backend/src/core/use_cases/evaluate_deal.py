"""Evaluate real estate property deals and compute investment metrics."""

from backend.src.core.entities.property import DealScore, PropertyEntity, ValuationEntity

# Standard French real estate benchmarks (EUR / m2 and monthly rent EUR / m2)
DEFAULT_CITY_PRICES: dict[str, float] = {
    "paris": 10000.0,
    "lyon": 4500.0,
    "marseille": 3600.0,
    "toulouse": 3400.0,
    "nice": 5200.0,
    "nantes": 3700.0,
    "strasbourg": 3400.0,
    "montpellier": 3500.0,
    "bordeaux": 4600.0,
    "lille": 3500.0,
    "rennes": 3900.0,
    "default": 3000.0,
}

DEFAULT_CITY_RENTS: dict[str, float] = {
    "paris": 32.0,
    "lyon": 16.5,
    "marseille": 14.5,
    "toulouse": 13.5,
    "nice": 17.5,
    "nantes": 14.0,
    "strasbourg": 13.5,
    "montpellier": 14.5,
    "bordeaux": 15.5,
    "lille": 14.5,
    "rennes": 14.0,
    "default": 11.5,
}


class EvaluateDealUseCase:
    """Computes valuation metrics, gross yield, and assigns a DealScore."""

    def __init__(
        self,
        city_benchmark_prices: dict[str, float] | None = None,
        city_benchmark_rents_per_sqm: dict[str, float] | None = None,
    ) -> None:
        self._prices = city_benchmark_prices or DEFAULT_CITY_PRICES
        self._rents = city_benchmark_rents_per_sqm or DEFAULT_CITY_RENTS

    def execute(self, prop: PropertyEntity) -> PropertyEntity:
        """Evaluate property and return updated entity with attached valuation."""
        benchmark_price = self._resolve_benchmark_price(prop.city)
        benchmark_rent = self._resolve_benchmark_rent(prop.city)

        actual_price_per_sqm = prop.price_per_sqm
        discount = round(((benchmark_price - actual_price_per_sqm) / benchmark_price) * 100, 2)
        annual_rent = benchmark_rent * prop.surface.square_meters * 12
        gross_yield = round((annual_rent / prop.price.amount) * 100, 2)
        score = self._compute_score(discount, gross_yield)

        valuation = ValuationEntity(
            estimated_market_price_per_sqm=benchmark_price,
            estimated_gross_yield=gross_yield,
            deal_score=score,
            discount_percentage=discount,
        )
        return PropertyEntity(
            id=prop.id,
            source=prop.source,
            external_id=prop.external_id,
            title=prop.title,
            property_type=prop.property_type,
            price=prop.price,
            surface=prop.surface,
            city=prop.city,
            postal_code=prop.postal_code,
            url=prop.url,
            rooms=prop.rooms,
            bedrooms=prop.bedrooms,
            description=prop.description,
            energy_grade=prop.energy_grade,
            coordinates=prop.coordinates,
            images=prop.images,
            valuation=valuation,
            created_at=prop.created_at,
        )

    def _resolve_benchmark_price(self, city: str) -> float:
        normalized = city.strip().lower()
        return self._prices.get(normalized, self._prices.get("default", 3000.0))

    def _resolve_benchmark_rent(self, city: str) -> float:
        normalized = city.strip().lower()
        return self._rents.get(normalized, self._rents.get("default", 11.5))

    def _compute_score(self, discount: float, gross_yield: float) -> DealScore:
        if (discount >= 15.0 and gross_yield >= 6.5) or discount >= 20.0 or gross_yield >= 8.0:
            return DealScore.EXCELLENT
        if gross_yield >= 5.5 or discount >= 8.0:
            return DealScore.HIGH_YIELD
        if discount < -10.0:
            return DealScore.OVERPRICED
        return DealScore.FAIR
