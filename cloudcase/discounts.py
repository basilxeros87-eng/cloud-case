"""
Cloud committed-discount handling (methodology doc Section 4.1).

Core rule: a discount only reduces the BASE CASE cost if the customer confirms
it's contractually locked in. Otherwise the proposal's assumed discount is
reported separately, and on-demand pricing is used as the honest baseline.
"""
from dataclasses import dataclass
from typing import Optional, List

from .models import DiscountAssumption
from .findings import Finding, SourceTier
from .pricing_data import TYPICAL_DISCOUNT_RANGES, DISCOUNT_SOURCE_TIER, DISCOUNT_SOURCE_URLS


@dataclass
class DiscountEvaluation:
    effective_compute_cost: float
    on_demand_cost: float
    applied_discount_pct: float
    findings: List[Finding]


def evaluate(on_demand_annual_cost: float, discount: Optional[DiscountAssumption]) -> DiscountEvaluation:
    if discount is None or discount.assumed_discount_pct is None:
        return DiscountEvaluation(
            effective_compute_cost=on_demand_annual_cost,
            on_demand_cost=on_demand_annual_cost,
            applied_discount_pct=0.0,
            findings=[],
        )

    findings: List[Finding] = []

    if not discount.is_contractually_confirmed:
        at_risk_annual = on_demand_annual_cost * discount.assumed_discount_pct
        term_key = 3 if (discount.commitment_term_years or 1) >= 2 else 1
        findings.append(Finding(
            category="discount",
            message=(
                f"Proposal assumes a {discount.assumed_discount_pct:.0%} discount from "
                f"{discount.provider} committed pricing, but this is not confirmed as an active, "
                "signed commitment. Base case uses on-demand pricing instead; treat the discount "
                "as an upside scenario, not a guaranteed saving."
            ),
            source_tier=SourceTier.ASSUMPTION,
            confirmed=False,
            dollar_impact=round(at_risk_annual, 2),
            region=discount.provider,
            source_url=DISCOUNT_SOURCE_URLS.get((discount.provider, term_key)),
        ))
        return DiscountEvaluation(
            effective_compute_cost=on_demand_annual_cost,
            on_demand_cost=on_demand_annual_cost,
            applied_discount_pct=0.0,
            findings=findings,
        )

    # Confirmed commitment: sanity-check the assumed discount against typical ranges.
    if discount.commitment_term_years is not None:
        term_key = 3 if discount.commitment_term_years >= 2 else 1
        typical_range = TYPICAL_DISCOUNT_RANGES.get((discount.provider, term_key))
        if typical_range and not (typical_range[0] - 0.05 <= discount.assumed_discount_pct <= typical_range[1] + 0.05):
            findings.append(Finding(
                category="discount",
                message=(
                    f"Assumed discount of {discount.assumed_discount_pct:.0%} for a "
                    f"{discount.commitment_term_years:.0f}-year {discount.provider} commitment is outside "
                    f"the typical {typical_range[0]:.0%}-{typical_range[1]:.0%} range — worth double-checking "
                    "against the actual contract terms."
                ),
                source_tier=SourceTier.SECONDARY_BENCHMARK if DISCOUNT_SOURCE_TIER == "secondary_benchmark" else SourceTier.PRIMARY_SOURCE,
                confirmed=True,  # the commitment itself is confirmed; this just flags the % looks unusual
                region=discount.provider,
                source_url=DISCOUNT_SOURCE_URLS.get((discount.provider, term_key)),
            ))

    effective_cost = on_demand_annual_cost * (1 - discount.assumed_discount_pct)
    return DiscountEvaluation(
        effective_compute_cost=round(effective_cost, 2),
        on_demand_cost=on_demand_annual_cost,
        applied_discount_pct=discount.assumed_discount_pct,
        findings=findings,
    )
