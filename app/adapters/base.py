from typing import Protocol

from app.models.market import MarketRegistryRecord, RouteInstruction


class RouteAdapter(Protocol):
    def prepare(self, market: MarketRegistryRecord) -> RouteInstruction: ...

