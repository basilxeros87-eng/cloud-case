"""Data egress / network transfer cost calculations."""
from .pricing_data import EGRESS_TIERS


def tiered_cost(total_gb: float, tiers: list) -> float:
    """Progressive/tiered billing calculation — analogous to a tax bracket.

    `tiers` is a list of (cumulative_upper_bound_gb, rate_per_gb) in ascending
    order. GB within each bracket are billed at that bracket's rate only.
    """
    if total_gb <= 0:
        return 0.0

    cost = 0.0
    prev_bound = 0.0
    remaining = total_gb

    for bound, rate in tiers:
        bracket_size = bound - prev_bound
        gb_in_bracket = min(remaining, bracket_size)
        if gb_in_bracket <= 0:
            break
        cost += gb_in_bracket * rate
        remaining -= gb_in_bracket
        prev_bound = bound
        if remaining <= 0:
            break

    return round(cost, 2)


def monthly_egress_cost(
    gb_per_month: float, provider: str, gcp_tier: str = "premium", azure_region: str = "na_eu"
) -> float:
    """Returns the monthly egress cost for a given provider.

    `gcp_tier` only matters when provider == "gcp": Google Cloud's Standard and
    Premium network tiers have different free allowances and rate structures,
    verified directly against cloud.google.com/network-tiers/pricing.

    `azure_region` only matters when provider == "azure": Azure Internet Egress is
    priced by source continent, not a single global rate, verified directly against
    azure.microsoft.com/en-us/pricing/details/bandwidth. One of "na_eu" (North
    America/Europe, the default), "asia_mea" (Asia excl. China, Australia,
    Middle East/Africa), or "south_america".
    """
    lookup_key = provider
    if provider == "gcp" and gcp_tier == "standard":
        lookup_key = "gcp_standard"
    elif provider == "azure":
        region_map = {
            "na_eu": "azure_na_eu",
            "asia_mea": "azure_asia_mea",
            "south_america": "azure_south_america",
        }
        if azure_region not in region_map:
            raise ValueError(f"Unknown azure_region: {azure_region}")
        lookup_key = region_map[azure_region]

    if lookup_key not in EGRESS_TIERS:
        raise ValueError(f"Unknown egress provider/tier combination: {provider}/{gcp_tier}/{azure_region}")

    return tiered_cost(gb_per_month, EGRESS_TIERS[lookup_key])


def annual_egress_cost(
    gb_per_month: float, provider: str, gcp_tier: str = "premium", azure_region: str = "na_eu"
) -> float:
    return round(monthly_egress_cost(gb_per_month, provider, gcp_tier, azure_region) * 12, 2)
