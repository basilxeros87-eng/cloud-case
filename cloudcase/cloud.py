"""Cloud annual cost model (methodology doc Section 4)."""
from dataclasses import dataclass
from typing import List

from .models import CloudInputs
from .findings import Finding, SourceTier
from . import discounts, egress, sql_licensing, pricing_data


@dataclass
class CloudCostResult:
    annual_costs: List[float]
    findings: List[Finding]
    discount_applied_pct: float
    annual_egress_cost: float


def annual_costs(inputs: CloudInputs, horizon_years: int, usage_growth_rate_annual: float = 0.0) -> CloudCostResult:
    findings: List[Finding] = []

    discount_eval = discounts.evaluate(inputs.annual_compute_cost_ondemand, inputs.discount)
    findings.extend(discount_eval.findings)

    egress_annual = egress.annual_egress_cost(
        inputs.egress_gb_per_month, inputs.egress_provider,
        azure_region=inputs.azure_egress_region or "na_eu",
        gcp_tier=inputs.gcp_egress_tier or "premium",
    )

    # Traceability finding for the egress rate actually used, so the report can point
    # back to exactly what pricing source and tier confidence backed this number —
    # honoring detail_source_tier where the top-level source_tier would overstate
    # confidence (AWS's free-tier amount is primary-sourced, but its detailed per-GB
    # tiers are not, and that distinction was previously dropped by the loader).
    egress_key = inputs.egress_provider
    if inputs.egress_provider == "gcp" and (inputs.gcp_egress_tier or "premium") == "standard":
        egress_key = "gcp_standard"
    elif inputs.egress_provider == "azure":
        egress_key = f"azure_{inputs.azure_egress_region or 'na_eu'}"
    egress_source = pricing_data.EGRESS_SOURCE_INFO.get(egress_key, {})
    effective_egress_tier = egress_source.get("detail_source_tier") or egress_source.get("source_tier", "secondary_benchmark")
    effective_egress_url = (
        egress_source.get("secondary_source_url") if effective_egress_tier == "secondary_benchmark"
        else egress_source.get("source_url")
    )
    findings.append(Finding(
        category="egress",
        message=(
            f"Egress priced using {egress_key} rates "
            f"({egress_source.get('region', 'unspecified region')}); "
            f"the detailed per-GB tier structure for this provider is {effective_egress_tier.replace('_', ' ')}."
        ),
        source_tier=effective_egress_tier,
        confirmed=True,
        source_url=effective_egress_url,
        region=egress_source.get("region"),
    ))
    if egress_annual == 0.0 and inputs.egress_gb_per_month == 0:
        findings.append(Finding(
            category="egress",
            message=(
                "Egress volume is stated as zero. Real migrations almost always generate some data "
                "transfer cost — confirm this wasn't simply omitted from the proposal rather than "
                "genuinely being zero."
            ),
            source_tier=SourceTier.ASSUMPTION,
            confirmed=False,
        ))

    db_licensing_cost = 0.0
    if inputs.sql_server is not None:
        sql_result = sql_licensing.evaluate(inputs.sql_server)
        findings.extend(sql_result.findings)
        if inputs.annual_database_licensing_cost_stated is not None:
            db_licensing_cost = inputs.annual_database_licensing_cost_stated
    elif inputs.annual_database_licensing_cost_stated is not None:
        db_licensing_cost = inputs.annual_database_licensing_cost_stated

    # DESIGN CHOICE, previously undocumented (found by external review): the usage growth
    # rate is applied to compute, storage, and egress — costs that scale with actual usage
    # volume — but NOT to annual_support_plan_cost or annual_cloud_ops_labor, which are
    # treated as comparatively fixed costs (a support tier or an ops headcount doesn't
    # necessarily scale linearly with usage the way metered resources do). This is a
    # reasonable modeling choice but was never written down anywhere, so an adviser
    # reading a report had no way to know which costs were projected to grow and which
    # were held flat across the horizon.
    costs = []
    for year in range(horizon_years):
        growth_factor = (1 + usage_growth_rate_annual) ** year
        year_cost = (
            discount_eval.effective_compute_cost * growth_factor
            + inputs.annual_storage_cost * growth_factor
            + egress_annual * growth_factor
            + db_licensing_cost
            + inputs.annual_support_plan_cost
            + inputs.annual_cloud_ops_labor
        )
        costs.append(round(year_cost, 2))

    return CloudCostResult(
        annual_costs=costs,
        findings=findings,
        discount_applied_pct=discount_eval.applied_discount_pct,
        annual_egress_cost=egress_annual,
    )
