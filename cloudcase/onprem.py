"""On-premises annual cost model (methodology doc Section 3)."""
from typing import List
from .models import OnPremInputs


def annual_costs(inputs: OnPremInputs, horizon_years: int) -> List[float]:
    """Returns a list of length horizon_years, one total on-prem cost per year.

    Hardware capex is spread straight-line over its useful life. If a hardware
    refresh is planned within the horizon, its cost is added in that specific year
    (this is one of the scenarios CloudCase should let users toggle: refresh vs.
    retain the existing hardware).
    """
    annual_depreciation = inputs.hardware_capex / inputs.useful_life_years if inputs.useful_life_years else 0.0

    costs = []
    for year in range(horizon_years):
        base = (
            annual_depreciation
            + inputs.annual_power_cooling
            + inputs.annual_facility
            + inputs.annual_licensing
            + inputs.annual_support
            + inputs.annual_it_labor
        )
        if inputs.hardware_refresh_year is not None and year == inputs.hardware_refresh_year:
            base += inputs.hardware_refresh_cost or 0.0

        base *= (1 + inputs.contingency_pct)
        costs.append(round(base, 2))

    return costs
