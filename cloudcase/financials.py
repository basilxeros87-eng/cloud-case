"""
Core financial math: NPV and payback period (nominal and discounted).

Methodology (see doc Section 2 and Section 7): a multi-year comparison should
report both a simple nominal break-even (easy to read) and a discounted
payback period using NPV (correct under standard capital-budgeting practice,
since it accounts for the time value of money).
"""
from typing import List, Optional


def npv(cashflows: List[float], discount_rate_annual: float) -> float:
    """cashflows[0] is year 0 (today), cashflows[i] is the net cash flow at year i."""
    return round(
        sum(cf / ((1 + discount_rate_annual) ** t) for t, cf in enumerate(cashflows)),
        2,
    )


def payback_period(cashflows: List[float]) -> Optional[float]:
    """Nominal (undiscounted) payback period, in fractional years.

    Returns None if cumulative cash flow never turns non-negative within the
    given horizon — meaning the proposal never breaks even in the modeled window.
    """
    cumulative = 0.0
    for t, cf in enumerate(cashflows):
        prev_cumulative = cumulative
        cumulative += cf
        if cumulative >= 0:
            if prev_cumulative >= 0:
                return float(t)
            fraction = (-prev_cumulative / cf) if cf != 0 else 0.0
            return (t - 1 + fraction) if t > 0 else fraction
    return None


def discounted_payback_period(cashflows: List[float], discount_rate_annual: float) -> Optional[float]:
    """Same as payback_period, but applied to discounted cash flows (DPP)."""
    discounted = [cf / ((1 + discount_rate_annual) ** t) for t, cf in enumerate(cashflows)]
    return payback_period(discounted)
