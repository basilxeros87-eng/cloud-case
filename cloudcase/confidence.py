"""
Confidence scoring (methodology doc Section 9).

Explicitly a PRODUCT DESIGN CHOICE, not a verified external standard — this
should be validated against real adviser feedback before being treated as final.
Rule-based and deterministic by design (no AI judgment call), per the
"AI cannot silently invent a number" principle.

This keys off Finding.category/source_tier/confirmed directly instead of
matching substrings in warning text (the old approach — checking for the word
"Unknown" in a sentence — was fragile and would break if wording changed).

UNKNOWN_INPUT_CATEGORIES vs KNOWN_ISSUE_CATEGORIES: these are deliberately
separate. A missing migration labor figure is a genuine unknown — CloudCase
doesn't know the real number. A SQL Server license violating the 180-day
Azure Hybrid Benefit dual-use limit is NOT unknown — the rule is certain and
the violation is certain, it's a known problem, not missing information.
Conflating the two (an earlier version of this scorer did) makes the
confidence explanation say "3 major cost inputs unknown" when actually only 2
are unknown and the third is a known compliance issue — different things that
both warrant caution, but for different reasons, and an adviser reading the
report should know which is which.
"""
from dataclasses import dataclass
from typing import List

from .findings import Finding

UNKNOWN_INPUT_CATEGORIES = {"migration_labor", "bubble_cost", "egress"}
KNOWN_ISSUE_CATEGORIES = {"sql_licensing"}


@dataclass
class ConfidenceResult:
    level: str  # "High" | "Medium" | "Low"
    reasons: List[str]
    unknown_count: int
    known_issue_count: int
    assumed_not_contracted_count: int


def evaluate(findings: List[Finding]) -> ConfidenceResult:
    # Count DISTINCT categories with an unresolved issue, not raw finding occurrences —
    # a single underlying unknown (e.g. dual-running duration) can produce more than one
    # Finding (one explaining the gap, one explaining a downstream consequence of it), and
    # counting each occurrence separately would inflate the score for something that's
    # really one open question, not two or three.
    #
    # NOTE: the egress-source-tier traceability finding cloud.py now emits is
    # confirmed=True (it's a factual note, not an unknown), so it never lands in this
    # count even though "egress" is in UNKNOWN_INPUT_CATEGORIES — only an actual
    # unconfirmed egress finding (e.g. the zero-egress-looks-omitted flag) would count.
    unknown_count = len({
        f.category for f in findings
        if f.category in UNKNOWN_INPUT_CATEGORIES and not f.confirmed
    })
    known_issue_count = len({
        f.category for f in findings
        if f.category in KNOWN_ISSUE_CATEGORIES and not f.confirmed
    })
    assumed_not_contracted_count = len({
        f.category for f in findings
        if f.category == "discount" and not f.confirmed
    })

    reasons: List[str] = []
    total_concerns = unknown_count + known_issue_count + assumed_not_contracted_count

    if total_concerns == 0:
        level = "High"
        reasons.append("All major cost categories are customer-supplied and sourced; no unconfirmed discounts or licensing issues found.")
    elif total_concerns <= 2:
        level = "Medium"
        if unknown_count:
            reasons.append(f"{unknown_count} major cost input(s) are unknown and using benchmark defaults.")
        if known_issue_count:
            reasons.append(f"{known_issue_count} known licensing/compliance issue(s) found — not unknown, but requiring follow-up.")
        if assumed_not_contracted_count:
            reasons.append(f"{assumed_not_contracted_count} discount(s) are assumed but not confirmed as contracted.")
    else:
        level = "Low"
        parts = []
        if unknown_count:
            parts.append(f"{unknown_count} unknown major cost input(s)")
        if known_issue_count:
            parts.append(f"{known_issue_count} known licensing/compliance issue(s)")
        if assumed_not_contracted_count:
            parts.append(f"{assumed_not_contracted_count} unconfirmed discount assumption(s)")
        reasons.append(
            ", ".join(parts) + " — treat the adjusted estimate as directional, "
            "not final, until these are resolved."
        )

    return ConfidenceResult(
        level=level, reasons=reasons,
        unknown_count=unknown_count, known_issue_count=known_issue_count,
        assumed_not_contracted_count=assumed_not_contracted_count,
    )
