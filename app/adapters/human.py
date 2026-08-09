from app.models.market import MarketRegistryRecord, RouteInstruction


class HumanRouteAdapter:
    def prepare(self, market: MarketRegistryRecord) -> RouteInstruction:
        return RouteInstruction(
            registry_id=market.registry_id,
            brand_or_program=market.brand_or_program,
            quote_url=str(market.quote_url) if market.quote_url else None,
            public_phone_route=market.public_phone_route,
            checkpoint=(
                "Confirm the official route and current eligibility, then complete the quote "
                "manually with truthful information. Stop before any purchase or binding step."
            ),
        )

