"""
Structured audit-trail findings.

Every warning/flag the engine produces used to be a plain string. That made it
readable but not machine-checkable: confidence.py had to guess at meaning by
matching substrings like "Unknown" in the text, which is fragile. This module
replaces that with a Finding record that carries its metadata explicitly, so
downstream code (confidence scoring, report rendering, a future adviser
sign-off UI) can rely on structured fields instead of parsing prose.
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


class SourceTier:
    """How trustworthy is the number behind this finding."""
    CUSTOMER_INPUT = "customer_input"            # supplied directly by the customer for this engagement
    PRIMARY_SOURCE = "primary_source"              # confirmed against the vendor's own documentation
    SECONDARY_BENCHMARK = "secondary_benchmark"     # from industry aggregators, not vendor-confirmed
    DESIGN_CHOICE = "design_choice"                  # a CloudCase modeling decision, not an external fact
    ASSUMPTION = "assumption"                          # a stated guess, explicitly not confirmed


@dataclass
class Finding:
    category: str                  # e.g. "migration_labor", "discount", "egress", "sql_licensing", "financial_assumption"
    message: str                   # human-readable explanation, same content that used to be the whole warning
    source_tier: str               # one of SourceTier.*
    confirmed: bool                # True if customer-confirmed / contractually backed, False if assumed or estimated
    dollar_impact: Optional[float] = None
    region: Optional[str] = None
    source_url: Optional[str] = None
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def is_unknown(self) -> bool:
        """True if this finding represents a genuinely unresolved input (not just
        an assumption the customer could confirm later, but something the engine
        had to estimate or flag as missing entirely)."""
        return self.source_tier in (SourceTier.ASSUMPTION,) or not self.confirmed
