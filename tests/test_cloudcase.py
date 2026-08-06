"""
Acceptance tests — every formula checked against a hand-calculated expected value.
Run with: pytest tests/ -v
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from cloudcase import egress, financials, sql_licensing, migration, confidence, pricing_data
from cloudcase.models import SqlServerInputs, MigrationInputs
from cloudcase.findings import Finding, SourceTier


# ---------------------------------------------------------------------------
# Egress tiered billing
# ---------------------------------------------------------------------------

def test_egress_aws_under_free_tier():
    assert egress.monthly_egress_cost(50, "aws") == 0.0


def test_egress_aws_hand_calculated():
    # 5000 GB: first 100 free, remaining 4900 GB at $0.09 = $441.00
    result = egress.monthly_egress_cost(5000, "aws")
    assert result == pytest.approx(441.00, abs=0.01)


def test_egress_aws_crosses_multiple_tiers():
    # 60,000 GB total.
    # 100 GB free.
    # Next 9,900 GB (up to 10,000) @ $0.09 = $891.00
    # Next 40,000 GB (10,000 -> 50,000) @ $0.085 = $3,400.00
    # Next 10,000 GB (50,000 -> 60,000) @ $0.07 = $700.00
    # Total = 891 + 3400 + 700 = 4991.00
    result = egress.monthly_egress_cost(60_000, "aws")
    assert result == pytest.approx(4991.00, abs=0.01)


def test_egress_azure_cheaper_than_aws_below_50tb():
    az = egress.monthly_egress_cost(5000, "azure")  # defaults to na_eu region
    aws = egress.monthly_egress_cost(5000, "aws")
    assert az < aws


def test_egress_azure_region_differentiation():
    # Verified directly against azure.microsoft.com/en-us/pricing/details/bandwidth:
    # South America is roughly double the North America/Europe rate at the entry tier,
    # and Asia/Australia/MEA sits in between. An earlier draft applied the NA/EU rate
    # globally, which would understate cost for these regions.
    na_eu = egress.monthly_egress_cost(5000, "azure", azure_region="na_eu")
    asia_mea = egress.monthly_egress_cost(5000, "azure", azure_region="asia_mea")
    south_america = egress.monthly_egress_cost(5000, "azure", azure_region="south_america")
    assert na_eu < asia_mea < south_america


def test_egress_gcp_standard_tier():
    # Verified against cloud.google.com/network-tiers/pricing directly:
    # 1100 GiB total, 200 GiB free, 900 GiB billable @ $0.085 = $76.50
    result = egress.monthly_egress_cost(1100, "gcp", gcp_tier="standard")
    assert result == pytest.approx(76.50, abs=0.01)


def test_egress_gcp_premium_free_allowance_is_much_smaller_than_aws_azure():
    # This is the exact error caught when checking Perplexity's critique against
    # Google's own pricing page: GCP Premium Tier's free allowance is ~1 GiB, not
    # 100 GB like AWS/Azure — an earlier draft wrongly assumed parity across providers.
    result_at_50gb = egress.monthly_egress_cost(50, "gcp", gcp_tier="premium")
    assert result_at_50gb > 0.0  # would incorrectly be $0.00 under the old (wrong) 100GB assumption


def test_egress_zero_is_zero():
    assert egress.monthly_egress_cost(0, "aws") == 0.0


# ---------------------------------------------------------------------------
# Financial math: payback period and NPV
# ---------------------------------------------------------------------------

def test_nominal_payback_hand_calculated():
    # Year0: -100 (migration cost), then +40/year.
    # Cumulative: -100, -60, -20, +20 -> crosses zero during year 3 (index 3),
    # at fraction 20/40 = 0.5 into that year -> payback = 2.5
    cashflows = [-100, 40, 40, 40, 40]
    result = financials.payback_period(cashflows)
    assert result == pytest.approx(2.5, abs=0.001)


def test_payback_never_breaks_even():
    cashflows = [-100, 10, 10, 10]
    assert financials.payback_period(cashflows) is None


def test_npv_hand_calculated():
    # NPV at 10% of [-100, 60, 60]:
    # -100/1.1^0 + 60/1.1^1 + 60/1.1^2
    # = -100 + 54.545454... + 49.586776...
    # = 4.132231...
    result = financials.npv([-100, 60, 60], 0.10)
    assert result == pytest.approx(4.13, abs=0.01)


def test_discounted_payback_is_later_than_nominal():
    # Discounting future savings should push the break-even point later (or equal),
    # never earlier, since it reduces the value of future cash flows.
    cashflows = [-100, 40, 40, 40, 40]
    nominal = financials.payback_period(cashflows)
    discounted = financials.discounted_payback_period(cashflows, 0.10)
    assert discounted >= nominal


# ---------------------------------------------------------------------------
# SQL Server licensing (Azure Hybrid Benefit)
# ---------------------------------------------------------------------------

def test_ahb_enterprise_general_purpose_ratio():
    sql = SqlServerInputs(
        edition="enterprise", on_prem_cores=8, software_assurance_active=True,
        licensing_approach="azure_hybrid_benefit", target_tier="general_purpose",
    )
    result = sql_licensing.evaluate(sql)
    assert result.vcores_available == 32.0  # 8 cores * 4 vCores/core
    assert result.is_valid_claim is True


def test_ahb_enterprise_business_critical_ratio():
    sql = SqlServerInputs(
        edition="enterprise", on_prem_cores=8, software_assurance_active=True,
        licensing_approach="azure_hybrid_benefit", target_tier="business_critical",
    )
    result = sql_licensing.evaluate(sql)
    assert result.vcores_available == 8.0  # 1-for-1


def test_ahb_standard_general_purpose_ratio():
    sql = SqlServerInputs(
        edition="standard", on_prem_cores=8, software_assurance_active=True,
        licensing_approach="azure_hybrid_benefit", target_tier="general_purpose",
    )
    result = sql_licensing.evaluate(sql)
    assert result.vcores_available == 8.0  # 1-for-1


def test_ahb_standard_business_critical_ratio_is_the_one_that_was_wrong_in_draft_one():
    # This is the exact gap caught when the drafted methodology was checked against
    # Microsoft's own docs: Standard Edition on Business Critical converts at
    # 4 on-prem cores -> 1 vCore, NOT 1-for-1.
    sql = SqlServerInputs(
        edition="standard", on_prem_cores=8, software_assurance_active=True,
        licensing_approach="azure_hybrid_benefit", target_tier="business_critical",
    )
    result = sql_licensing.evaluate(sql)
    assert result.vcores_available == 2.0  # 8 cores / 4 = 2 vCores
    assert any("less favorable" in f.message for f in result.findings)
    # This finding is informational (the rule is correctly primary-sourced and understood),
    # not an unresolved unknown, so it should be tagged confirmed=True.
    matching = [f for f in result.findings if "less favorable" in f.message][0]
    assert matching.source_tier == SourceTier.PRIMARY_SOURCE
    assert matching.confirmed is True


def test_ahb_without_software_assurance_is_invalid():
    sql = SqlServerInputs(
        edition="enterprise", on_prem_cores=8, software_assurance_active=False,
        licensing_approach="azure_hybrid_benefit", target_tier="general_purpose",
    )
    result = sql_licensing.evaluate(sql)
    assert result.is_valid_claim is False


def test_ahb_dual_use_beyond_180_days_flagged():
    sql = SqlServerInputs(
        edition="enterprise", on_prem_cores=8, software_assurance_active=True,
        licensing_approach="azure_hybrid_benefit", target_tier="general_purpose",
        dual_use_days_planned=270,
    )
    result = sql_licensing.evaluate(sql)
    assert result.is_valid_claim is False
    assert any("180" in f.message for f in result.findings)


def test_license_mobility_to_unconfirmed_cloud_is_flagged():
    sql = SqlServerInputs(
        edition="enterprise", on_prem_cores=8, software_assurance_active=True,
        licensing_approach="license_mobility", target_cloud="gcp",
    )
    result = sql_licensing.evaluate(sql)
    assert result.is_valid_claim is False


def test_license_mobility_to_aws_is_confirmed():
    sql = SqlServerInputs(
        edition="enterprise", on_prem_cores=8, software_assurance_active=True,
        licensing_approach="license_mobility", target_cloud="aws",
    )
    result = sql_licensing.evaluate(sql)
    assert result.is_valid_claim is True


# ---------------------------------------------------------------------------
# Migration / bubble cost
# ---------------------------------------------------------------------------

def test_bubble_cost_hand_calculated():
    mig = MigrationInputs(
        inventory_server_count=10, stated_labor_cost=100_000,
        dual_running_months=3,
    )
    result = migration.evaluate(mig, onprem_monthly_run_cost=5_000, cloud_monthly_run_cost=4_000)
    # 3 months * (5000 + 4000) = 27,000
    assert result.bubble_cost == pytest.approx(27_000, abs=0.01)


def test_missing_labor_cost_flagged_not_defaulted_to_real_zero():
    mig = MigrationInputs(inventory_server_count=10, stated_labor_cost=None, dual_running_months=2)
    result = migration.evaluate(mig, onprem_monthly_run_cost=5_000, cloud_monthly_run_cost=4_000)
    matching = [f for f in result.findings if "not provided" in f.message]
    assert matching
    assert matching[0].category == "migration_labor"
    assert matching[0].source_tier == SourceTier.SECONDARY_BENCHMARK
    assert matching[0].confirmed is False
    assert matching[0].dollar_impact is not None and matching[0].dollar_impact > 0


def test_labor_below_benchmark_flagged():
    # 10 servers * $3,000 low benchmark = $30,000 minimum expected; $5,000 is well below.
    mig = MigrationInputs(inventory_server_count=10, stated_labor_cost=5_000, dual_running_months=1)
    result = migration.evaluate(mig, onprem_monthly_run_cost=1_000, cloud_monthly_run_cost=1_000)
    assert any("below the typical benchmark" in f.message for f in result.findings)


# ---------------------------------------------------------------------------
# Pricing data loader (YAML config, not hardcoded Python)
# ---------------------------------------------------------------------------

def test_pricing_data_loaded_from_yaml_not_hardcoded():
    # Sanity check the loader actually populated everything the rest of the
    # codebase depends on, with the right source-tier tagging.
    assert pricing_data.EGRESS_SOURCE_INFO["gcp"]["source_tier"] == "primary_source"
    assert pricing_data.DISCOUNT_SOURCE_TIER == "secondary_benchmark"
    assert pricing_data.SQL_LICENSING_SOURCE_TIER == "primary_source"
    assert pricing_data.METHODOLOGY_VERSION == "0.1"
    # The AHB ratio that was originally wrong should load correctly from YAML.
    assert pricing_data.AHB_VCORES_PER_CORE[("standard", "business_critical")] == 0.25


# ---------------------------------------------------------------------------
# Confidence scoring (structured, not string-matching)
# ---------------------------------------------------------------------------

def test_confidence_high_when_all_findings_confirmed():
    findings = [
        Finding(category="migration_labor", message="ok", source_tier=SourceTier.CUSTOMER_INPUT, confirmed=True),
        Finding(category="discount", message="ok", source_tier=SourceTier.CUSTOMER_INPUT, confirmed=True),
    ]
    result = confidence.evaluate(findings)
    assert result.level == "High"
    assert result.unknown_count == 0
    assert result.assumed_not_contracted_count == 0


def test_confidence_low_with_multiple_unknowns():
    findings = [
        Finding(category="migration_labor", message="missing", source_tier=SourceTier.SECONDARY_BENCHMARK, confirmed=False),
        Finding(category="bubble_cost", message="missing", source_tier=SourceTier.ASSUMPTION, confirmed=False),
        Finding(category="discount", message="not contracted", source_tier=SourceTier.ASSUMPTION, confirmed=False),
    ]
    result = confidence.evaluate(findings)
    assert result.level == "Low"
    assert result.unknown_count == 2
    assert result.assumed_not_contracted_count == 1
