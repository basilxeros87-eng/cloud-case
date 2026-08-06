"""
Engine orchestrator: runs every module against a full AssessmentInputs bundle
and produces a single Report comparing the vendor's claim against CloudCase's
independently rebuilt estimate.
"""
from dataclasses import dataclass, field
from typing import List, Optional

from . import onprem, cloud, migration, financials, confidence, pricing_data
from .models import AssessmentInputs
from .findings import Finding, SourceTier

DEFAULT_ILLUSTRATIVE_DISCOUNT_RATE = 0.10  # used only if the customer doesn't know their own hurdle rate


@dataclass
class ScenarioResult:
    name: str
    adjusted_total_savings: float
    nominal_payback_years: Optional[float]
    discounted_payback_years: Optional[float]


@dataclass
class Report:
    claimed_savings: float
    adjusted_savings_expected: float
    difference: float
    confidence_level: str
    confidence_reasons: List[str]
    findings: List[Finding]
    scenarios: List[ScenarioResult]
    discount_rate_used: float
    discount_rate_was_assumed: bool
    onprem_annual_costs: List[float]
    cloud_annual_costs: List[float]
    migration_one_time_cost: float
    migration_bubble_cost: float
    methodology_version: str = pricing_data.METHODOLOGY_VERSION
    pricing_snapshot_date: str = pricing_data.PRICING_SNAPSHOT_DATE


def _run_core(inputs: AssessmentInputs, *, force_discount_confirmed: Optional[bool] = None):
    """Runs on-prem, cloud, and migration calculations once. Returns
    (onprem_costs, cloud_costs, migration_result, findings). Stress-test multipliers
    are applied afterward, in run_assessment, directly to the resulting cost figures —
    not to the inputs — so that stress-testing works correctly whether a cost was
    customer-stated or benchmark-estimated (an estimated cost still needs to be
    stressable; multiplying only stated inputs would silently skip it)."""
    findings: List[Finding] = []

    onprem_costs = onprem.annual_costs(inputs.onprem, inputs.financials.horizon_years)

    # Apply scenario override to the discount confirmation flag, if requested.
    cloud_inputs = inputs.cloud
    if force_discount_confirmed is not None and cloud_inputs.discount is not None:
        import copy
        cloud_inputs = copy.deepcopy(cloud_inputs)
        cloud_inputs.discount.is_contractually_confirmed = force_discount_confirmed

    cloud_result = cloud.annual_costs(
        cloud_inputs, inputs.financials.horizon_years, inputs.financials.usage_growth_rate_annual
    )
    findings.extend(cloud_result.findings)

    onprem_monthly = onprem_costs[0] / 12 if onprem_costs else 0.0
    cloud_monthly = cloud_result.annual_costs[0] / 12 if cloud_result.annual_costs else 0.0

    migration_result = migration.evaluate(inputs.migration, onprem_monthly, cloud_monthly)
    findings.extend(migration_result.findings)

    return onprem_costs, cloud_result, migration_result, findings


def _build_cashflows(onprem_costs, cloud_costs, one_time_cost, bubble_cost):
    """Net cash flow per year = onprem_cost - cloud_cost (positive = savings from
    migrating). Year 0 additionally absorbs the one-time migration cost and the
    dual-running bubble cost."""
    cashflows = []
    for year, (op, cl) in enumerate(zip(onprem_costs, cloud_costs)):
        net = op - cl
        if year == 0:
            net -= (one_time_cost + bubble_cost)
        cashflows.append(round(net, 2))
    return cashflows


def run_assessment(inputs: AssessmentInputs) -> Report:
    discount_rate = inputs.financials.discount_rate_annual
    discount_rate_was_assumed = discount_rate is None
    if discount_rate is None:
        discount_rate = DEFAULT_ILLUSTRATIVE_DISCOUNT_RATE

    # --- Expected case: exactly as stated in the proposal/customer inputs ---
    onprem_costs, cloud_result, migration_result, findings = _run_core(inputs)
    bubble_cost = migration_result.bubble_cost
    cashflows = _build_cashflows(onprem_costs, cloud_result.annual_costs, migration_result.one_time_cost, bubble_cost)

    adjusted_savings_expected = round(sum(cashflows), 2)
    nominal_payback = financials.payback_period(cashflows)
    discounted_payback = financials.discounted_payback_period(cashflows, discount_rate)

    if discount_rate_was_assumed:
        findings.append(Finding(
            category="financial_assumption",
            message=(
                f"No customer-supplied discount rate was provided; using an illustrative "
                f"{DEFAULT_ILLUSTRATIVE_DISCOUNT_RATE:.0%} for the discounted view. Confirm the "
                "organization's actual cost of capital / hurdle rate for a precise number."
            ),
            source_tier=SourceTier.DESIGN_CHOICE,
            confirmed=False,
        ))

    if migration_result.bubble_cost == 0.0 and inputs.migration.dual_running_months is None:
        findings.append(Finding(
            category="bubble_cost",
            message=(
                "Dual-running duration is completely unknown, so no bubble cost could be estimated "
                "(unlike labor cost, there's no sourced industry benchmark for typical overlap length "
                "to estimate from). If any overlap actually occurs, the real downside is worse than "
                "the downside case shown below reflects."
            ),
            source_tier=SourceTier.DESIGN_CHOICE,
            confirmed=False,
        ))

    # --- Downside case: dual-running takes 2x as long (if known), labor runs 20% over,
    # and the assumed discount does not materialize. Applied to the OUTPUT costs, so this
    # correctly stresses both customer-stated and benchmark-estimated figures. ---
    op_d, cloud_d, mig_d, _ = _run_core(inputs, force_discount_confirmed=False)
    stressed_one_time = mig_d.one_time_cost * 1.2
    stressed_bubble = mig_d.bubble_cost * 2.0
    cashflows_downside = _build_cashflows(op_d, cloud_d.annual_costs, stressed_one_time, stressed_bubble)
    downside_savings = round(sum(cashflows_downside), 2)

    # --- Best case: confirmed discount applies, no cost overruns ---
    op_b, cloud_b, mig_b, _ = _run_core(inputs, force_discount_confirmed=True)
    cashflows_best = _build_cashflows(op_b, cloud_b.annual_costs, mig_b.one_time_cost, mig_b.bubble_cost)
    best_savings = round(sum(cashflows_best), 2)

    scenarios = [
        ScenarioResult(
            name="Best case",
            adjusted_total_savings=best_savings,
            nominal_payback_years=financials.payback_period(cashflows_best),
            discounted_payback_years=financials.discounted_payback_period(cashflows_best, discount_rate),
        ),
        ScenarioResult(
            name="Expected case",
            adjusted_total_savings=adjusted_savings_expected,
            nominal_payback_years=nominal_payback,
            discounted_payback_years=discounted_payback,
        ),
        ScenarioResult(
            name="Downside case",
            adjusted_total_savings=downside_savings,
            nominal_payback_years=financials.payback_period(cashflows_downside),
            discounted_payback_years=financials.discounted_payback_period(cashflows_downside, discount_rate),
        ),
    ]

    confidence_result = confidence.evaluate(findings)

    return Report(
        claimed_savings=inputs.proposal.claimed_total_savings,
        adjusted_savings_expected=adjusted_savings_expected,
        difference=round(inputs.proposal.claimed_total_savings - adjusted_savings_expected, 2),
        confidence_level=confidence_result.level,
        confidence_reasons=confidence_result.reasons,
        findings=findings,
        scenarios=scenarios,
        discount_rate_used=discount_rate,
        discount_rate_was_assumed=discount_rate_was_assumed,
        onprem_annual_costs=onprem_costs,
        cloud_annual_costs=cloud_result.annual_costs,
        migration_one_time_cost=migration_result.one_time_cost,
        migration_bubble_cost=bubble_cost,
    )
