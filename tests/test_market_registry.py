from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.models.market import DistributionType, MarketRegistryRecord
from app.models.status import MarketStatus
from app.services.route_planner import RoutePlanner


EXPECTED = {
    "quoted_comparable",
    "quoted_non_comparable",
    "estimate_only",
    "callback_required",
    "manual_handoff",
    "ineligible",
    "affinity_restricted",
    "specialty_only",
    "duplicate_rate_source",
    "not_currently_writing",
    "blocked",
    "unreachable",
    "unresolved",
}


def market(registry_id: str, rate_source: str, with_route: bool = True):
    return MarketRegistryRecord(
        registry_id=registry_id,
        legal_underwriter="Synthetic Underwriter",
        insurer_group="Synthetic Group",
        brand_or_program=registry_id,
        distribution_type=DistributionType.DIRECT_WRITER,
        product_scope=["synthetic auto"],
        distinct_rate_source_id=rate_source,
        quote_url="https://example.invalid/quote" if with_route else None,
        public_phone_route=None,
        licensed_intermediary=None,
        requirements=[],
        automation_notes="synthetic test route",
        status=MarketStatus.MANUAL_HANDOFF if with_route else MarketStatus.UNRESOLVED,
        source_url="https://example.invalid/source",
        last_verified_at=datetime.now(timezone.utc),
        evidence_artifact=None,
    )


def test_status_enum_is_exactly_the_official_vocabulary():
    assert {item.value for item in MarketStatus} == EXPECTED
    assert len(MarketStatus) == 13


def test_planner_deduplicates_only_by_distinct_rate_source():
    decisions = RoutePlanner().plan(
        [market("first", "shared"), market("second", "shared"), market("third", "other")]
    )
    assert decisions[0].immediate_status is None
    assert decisions[1].immediate_status == MarketStatus.DUPLICATE_RATE_SOURCE
    assert decisions[1].selected_registry_id == "first"
    assert decisions[2].immediate_status is None


def test_manual_route_is_pending_and_route_without_facts_is_unresolved():
    manual, unresolved = RoutePlanner().plan(
        [market("manual", "one"), market("unknown", "two", with_route=False)]
    )
    assert manual.immediate_status is None
    assert unresolved.immediate_status == MarketStatus.UNRESOLVED


def test_direct_writer_null_underwriter_requires_explicit_later_resolution():
    record = market("deferred", "deferred-source")
    values = record.model_dump()
    values["legal_underwriter"] = None
    values["automation_notes"] = (
        "The exact legal underwriter must be captured from the returned quote."
    )
    deferred = MarketRegistryRecord.model_validate(values)
    assert deferred.legal_underwriter is None

    values["automation_notes"] = "Human route with no underwriter resolution note."
    with pytest.raises(ValidationError, match="later resolution is explicit"):
        MarketRegistryRecord.model_validate(values)

    values["automation_notes"] = (
        "The exact legal underwriter must be captured from the returned quote."
    )
    values["status"] = MarketStatus.QUOTED_COMPARABLE
    with pytest.raises(ValidationError, match="later resolution is explicit"):
        MarketRegistryRecord.model_validate(values)
