"""One-time migration cost and dual-running ("bubble") cost (methodology doc Sections 5-6)."""
from dataclasses import dataclass
from typing import List, Optional

from .models import MigrationInputs
from .findings import Finding, SourceTier
from .pricing_data import MIGRATION_LABOR_BENCHMARKS, LABOR_BENCHMARK_SOURCE_URL


@dataclass
class MigrationCostResult:
    one_time_cost: float
    bubble_cost: float
    findings: List[Finding]


def evaluate(
    migration: MigrationInputs,
    onprem_monthly_run_cost: float,
    cloud_monthly_run_cost: float,
) -> MigrationCostResult:
    findings: List[Finding] = []

    labor_cost = migration.stated_labor_cost
    if labor_cost is None:
        low = migration.inventory_server_count * MIGRATION_LABOR_BENCHMARKS["simple_per_workload_low"]
        high = migration.inventory_server_count * MIGRATION_LABOR_BENCHMARKS["simple_per_workload_high"]
        estimated = (low + high) / 2
        findings.append(Finding(
            category="migration_labor",
            message=(
                f"Migration labor cost was not provided in the proposal — one of the most commonly "
                f"omitted line items. Using a benchmark-based estimate of ${estimated:,.0f} "
                f"(midpoint of the ${low:,.0f}-${high:,.0f} typical range for "
                f"{migration.inventory_server_count} servers) so the adjusted total isn't silently "
                "understated. This is an ESTIMATE, not a customer-confirmed figure — flagged as Unknown "
                "for confidence-scoring purposes and should be replaced with a real quote."
            ),
            source_tier=SourceTier.SECONDARY_BENCHMARK,
            confirmed=False,
            dollar_impact=round(estimated, 2),
            source_url=LABOR_BENCHMARK_SOURCE_URL,
        ))
        labor_cost = estimated
    else:
        low = migration.inventory_server_count * MIGRATION_LABOR_BENCHMARKS["simple_per_workload_low"]
        high = migration.inventory_server_count * MIGRATION_LABOR_BENCHMARKS["simple_per_workload_high"]
        if labor_cost < low:
            findings.append(Finding(
                category="migration_labor",
                message=(
                    f"Stated migration labor cost (${labor_cost:,.0f}) is below the typical benchmark "
                    f"range of ${low:,.0f}-${high:,.0f} for {migration.inventory_server_count} servers "
                    "on a simple lift-and-shift — worth confirming this isn't understated, especially "
                    "if any re-architecture work is involved."
                ),
                source_tier=SourceTier.SECONDARY_BENCHMARK,
                confirmed=True,  # customer did supply a figure; this just flags it looks low
                dollar_impact=round(low - labor_cost, 2),
                source_url=LABOR_BENCHMARK_SOURCE_URL,
            ))

    if migration.dual_running_months is None:
        findings.append(Finding(
            category="bubble_cost",
            message=(
                "Dual-running (overlap) period was not specified in the proposal. Assuming zero "
                "overlap is rarely realistic — treat this as Unknown until confirmed, not as a real zero."
            ),
            source_tier=SourceTier.ASSUMPTION,
            confirmed=False,
        ))
        bubble_cost = 0.0
    else:
        bubble_cost = migration.dual_running_months * (onprem_monthly_run_cost + cloud_monthly_run_cost)

    one_time_cost = labor_cost + migration.other_one_time_costs + (migration.assessment_phase_cost or 0.0)

    return MigrationCostResult(
        one_time_cost=round(one_time_cost, 2),
        bubble_cost=round(bubble_cost, 2),
        findings=findings,
    )
