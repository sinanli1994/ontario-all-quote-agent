from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4

from app.models.quote import BillingPeriod, NormalizedQuote, QuoteResultInput


class QuoteNormalizer:
    def normalize(self, quote: QuoteResultInput) -> NormalizedQuote:
        multiplier = Decimal("12") if quote.billing_period == BillingPeriod.MONTHLY else Decimal("1")
        annual = (quote.original_premium * multiplier).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        return NormalizedQuote(
            quote_id=str(uuid4()),
            provider_name=quote.provider_name,
            original_premium=quote.original_premium,
            billing_period=quote.billing_period,
            currency=quote.currency,
            annual_premium=annual,
            coverages=quote.coverages,
            quote_reference_id=quote.quote_reference_id,
            effective_date=quote.effective_date,
            expiry_or_guarantee_date=quote.expiry_or_guarantee_date,
            verification_may_change_premium=quote.verification_may_change_premium,
            captured_at=quote.captured_at or datetime.now(timezone.utc),
        )

