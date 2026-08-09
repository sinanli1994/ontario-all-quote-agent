from dataclasses import dataclass

from app.models.market import MarketRegistryRecord
from app.models.status import MarketStatus


@dataclass(frozen=True)
class PlanDecision:
    market: MarketRegistryRecord
    immediate_status: MarketStatus | None = None
    selected_registry_id: str | None = None


class RoutePlanner:
    def plan(self, records: list[MarketRegistryRecord]) -> list[PlanDecision]:
        decisions: list[PlanDecision] = []
        selected_by_rate_source: dict[str, str] = {}
        for record in records:
            selected = selected_by_rate_source.get(record.distinct_rate_source_id)
            if selected is not None:
                decisions.append(
                    PlanDecision(
                        market=record,
                        immediate_status=MarketStatus.DUPLICATE_RATE_SOURCE,
                        selected_registry_id=selected,
                    )
                )
                continue
            selected_by_rate_source[record.distinct_rate_source_id] = record.registry_id
            if record.status not in {
                MarketStatus.MANUAL_HANDOFF,
                MarketStatus.UNRESOLVED,
            }:
                decisions.append(
                    PlanDecision(market=record, immediate_status=record.status)
                )
                continue
            if record.quote_url or record.public_phone_route:
                decisions.append(PlanDecision(market=record))
            else:
                decisions.append(
                    PlanDecision(
                        market=record,
                        immediate_status=(
                            record.status
                            if record.status != MarketStatus.MANUAL_HANDOFF
                            else MarketStatus.UNRESOLVED
                        ),
                    )
                )
        return decisions
