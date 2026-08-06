"""
SQL Server licensing checks — Azure Hybrid Benefit and License Mobility.

This is the highest-stakes module: a wrong conversion ratio here can swing a
business case by hundreds of thousands of dollars. Every rule implemented is
sourced from Microsoft's own documentation (see methodology doc Section 8 and
cloudcase/data/sql_licensing_rules.yaml).
"""
from dataclasses import dataclass
from typing import List, Optional

from .models import SqlServerInputs
from .findings import Finding, SourceTier
from .pricing_data import (
    AHB_VCORES_PER_CORE,
    AHB_DUAL_USE_MAX_DAYS,
    LICENSE_MOBILITY_CONFIRMED_TARGETS,
    SQL_LICENSING_SOURCE_URL,
)


@dataclass
class SqlLicensingResult:
    vcores_available: Optional[float]
    findings: List[Finding]
    is_valid_claim: bool


def _finding(message: str, confirmed: bool, dollar_impact: Optional[float] = None) -> Finding:
    return Finding(
        category="sql_licensing",
        message=message,
        source_tier=SourceTier.PRIMARY_SOURCE,
        confirmed=confirmed,
        source_url=SQL_LICENSING_SOURCE_URL,
        dollar_impact=dollar_impact,
    )


def evaluate(sql: SqlServerInputs) -> SqlLicensingResult:
    findings: List[Finding] = []
    vcores_available = None
    is_valid_claim = True

    if sql.licensing_approach == "none" or sql.licensing_approach == "license_included":
        # No SA-derived benefit is being claimed; nothing to validate here.
        return SqlLicensingResult(vcores_available=None, findings=[], is_valid_claim=True)

    if not sql.software_assurance_active:
        findings.append(_finding(
            "Proposal assumes Azure Hybrid Benefit or License Mobility, but Software "
            "Assurance is not active. Neither benefit is available without active SA — "
            "this claim is invalid as stated.",
            confirmed=False,
        ))
        is_valid_claim = False
        return SqlLicensingResult(vcores_available=None, findings=findings, is_valid_claim=is_valid_claim)

    if sql.licensing_approach == "azure_hybrid_benefit":
        if sql.target_tier is None:
            findings.append(_finding(
                "Azure Hybrid Benefit claimed but no target tier (General Purpose / "
                "Business Critical) specified — cannot verify the conversion ratio.",
                confirmed=False,
            ))
            is_valid_claim = False
        else:
            key = (sql.edition, sql.target_tier)
            ratio = AHB_VCORES_PER_CORE.get(key)
            if ratio is None:
                findings.append(_finding(f"No known Azure Hybrid Benefit ratio for {key}.", confirmed=False))
                is_valid_claim = False
            else:
                vcores_available = sql.on_prem_cores * ratio
                if sql.edition == "standard" and sql.target_tier == "business_critical":
                    findings.append(_finding(
                        "Standard Edition on Business Critical tier converts at 4 on-prem cores "
                        "per 1 vCore — a much less favorable ratio than General Purpose (1-for-1). "
                        "Confirm the proposal used this ratio, not the more generous Enterprise ratio.",
                        confirmed=True,
                    ))

        if sql.dual_use_days_planned is not None and sql.dual_use_days_planned > AHB_DUAL_USE_MAX_DAYS:
            findings.append(_finding(
                f"Proposal assumes {sql.dual_use_days_planned} days of dual on-prem/cloud use under "
                f"Azure Hybrid Benefit, but the migration allowance is only {AHB_DUAL_USE_MAX_DAYS} days. "
                "After that, on-premises use of the license must stop entirely — this likely "
                "understates either the dual-running cost or a licensing compliance gap.",
                confirmed=False,
            ))
            is_valid_claim = False

    elif sql.licensing_approach == "license_mobility":
        if sql.target_cloud is None:
            findings.append(_finding("License Mobility claimed but no target cloud specified.", confirmed=False))
            is_valid_claim = False
        elif sql.target_cloud not in LICENSE_MOBILITY_CONFIRMED_TARGETS:
            findings.append(_finding(
                f"License Mobility to '{sql.target_cloud}' is not confirmed in Microsoft's published "
                f"FAQ (which names Azure IaaS and AWS EC2 specifically). Verify against Microsoft's "
                f"current authorized-partner list before relying on this — do not assume eligibility.",
                confirmed=False,
            ))
            is_valid_claim = False
        else:
            findings.append(_finding(
                "Note: License Mobility carries no special discount for virtualized workloads "
                "(no 4-to-1 core benefit like Azure Hybrid Benefit) — confirm the proposal isn't "
                "double-counting both benefits or applying the wrong conversion ratio.",
                confirmed=True,
            ))

    return SqlLicensingResult(vcores_available=vcores_available, findings=findings, is_valid_claim=is_valid_claim)
