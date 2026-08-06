"""Formats an engine Report as JSON or a plain-text summary."""
import json
from dataclasses import asdict

from .engine import Report


def to_dict(report: Report) -> dict:
    return asdict(report)


def to_json(report: Report) -> str:
    return json.dumps(to_dict(report), indent=2)


def to_text(report: Report) -> str:
    lines = []
    lines.append("=" * 60)
    lines.append("CloudCase Independent Assessment")
    lines.append("=" * 60)
    lines.append(f"Vendor proposal claims:      ${report.claimed_savings:,.0f} savings")
    lines.append(f"CloudCase adjusted estimate: ${report.adjusted_savings_expected:,.0f} savings")
    lines.append(f"Difference:                  ${report.difference:,.0f}")
    lines.append(f"Confidence:                  {report.confidence_level}")
    lines.append(f"Methodology version {report.methodology_version}, pricing snapshot {report.pricing_snapshot_date}")
    lines.append("")
    lines.append("Scenarios:")
    for s in report.scenarios:
        payback = f"{s.discounted_payback_years:.1f} yrs (discounted)" if s.discounted_payback_years is not None else "never within horizon"
        lines.append(f"  {s.name:15s} ${s.adjusted_total_savings:>12,.0f}   break-even: {payback}")
    lines.append("")
    lines.append("Confidence reasons:")
    for r in report.confidence_reasons:
        lines.append(f"  - {r}")
    lines.append("")
    lines.append("Findings (audit trail — source tier / confirmed / $ impact / message):")
    for f in report.findings:
        impact = f"${f.dollar_impact:,.0f}" if f.dollar_impact is not None else "n/a"
        confirmed = "confirmed" if f.confirmed else "UNCONFIRMED"
        lines.append(f"  [{f.category} | {f.source_tier} | {confirmed} | impact {impact}]")
        lines.append(f"    {f.message}")
    lines.append("")
    lines.append(
        f"Migration one-time cost: ${report.migration_one_time_cost:,.0f}   "
        f"Dual-running (bubble) cost: ${report.migration_bubble_cost:,.0f}"
    )
    lines.append(
        f"Discount rate used for NPV: {report.discount_rate_used:.1%} "
        f"({'assumed illustrative default' if report.discount_rate_was_assumed else 'customer-supplied'})"
    )
    return "\n".join(lines)
