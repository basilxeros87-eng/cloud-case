"""
Input/output data structures for the CloudCase calculation engine.

Every field that can legitimately be "we don't know this" uses None rather than
a default value, per the core principle in the methodology doc: unknown inputs
are marked Unknown, never silently defaulted.
"""
from dataclasses import dataclass, field
from typing import Optional, List, Literal

Provider = Literal["aws", "azure", "gcp"]
SqlEdition = Literal["enterprise", "standard"]
SqlTier = Literal["general_purpose", "business_critical"]
LicensingApproach = Literal["azure_hybrid_benefit", "license_mobility", "license_included", "none"]


@dataclass
class OnPremInputs:
    hardware_capex: float
    useful_life_years: int
    annual_power_cooling: float
    annual_facility: float
    annual_licensing: float
    annual_support: float
    annual_it_labor: float
    contingency_pct: float = 0.0
    hardware_refresh_year: Optional[int] = None  # year index (0-based) a refresh capex hits, if planned
    hardware_refresh_cost: Optional[float] = None


@dataclass
class DiscountAssumption:
    provider: Provider
    commitment_term_years: Optional[float] = None  # 1 or 3, typically
    assumed_discount_pct: Optional[float] = None    # what the proposal assumes
    is_contractually_confirmed: bool = False         # True only if customer confirms a signed commitment


@dataclass
class SqlServerInputs:
    edition: SqlEdition
    on_prem_cores: int
    software_assurance_active: bool
    licensing_approach: LicensingApproach
    target_tier: Optional[SqlTier] = None            # required if azure_hybrid_benefit
    target_cloud: Optional[Provider] = None           # required if license_mobility
    dual_use_days_planned: Optional[int] = None        # how long proposal assumes dual-use runs


@dataclass
class CloudInputs:
    annual_compute_cost_ondemand: float
    annual_storage_cost: float
    egress_gb_per_month: float
    egress_provider: Provider
    annual_support_plan_cost: float
    annual_cloud_ops_labor: float
    azure_egress_region: Optional[Literal["na_eu", "asia_mea", "south_america"]] = None  # only used if egress_provider == "azure"; defaults to na_eu behavior if unset
    gcp_egress_tier: Optional[Literal["premium", "standard"]] = None  # only used if egress_provider == "gcp"; defaults to premium if unset (Bug found by external code review: this field didn't exist at all, so GCP Standard Tier pricing was unreachable even though egress.py and the YAML both supported it — cloud.py always defaulted to Premium regardless of what a proposal actually specified.)
    discount: Optional[DiscountAssumption] = None
    sql_server: Optional[SqlServerInputs] = None
    annual_database_licensing_cost_stated: Optional[float] = None  # what the proposal states, for comparison


@dataclass
class MigrationInputs:
    inventory_server_count: int
    stated_labor_cost: Optional[float]         # None = not provided in proposal
    other_one_time_costs: float = 0.0
    dual_running_months: Optional[float] = None  # None = not provided in proposal
    assessment_phase_cost: Optional[float] = None


@dataclass
class FinancialAssumptions:
    horizon_years: int = 5
    discount_rate_annual: Optional[float] = None  # None = unknown; engine will flag and use illustrative default
    usage_growth_rate_annual: float = 0.0


@dataclass
class ProposalClaim:
    claimed_total_savings: float
    claimed_breakeven_years: Optional[float] = None


@dataclass
class AssessmentInputs:
    onprem: OnPremInputs
    cloud: CloudInputs
    migration: MigrationInputs
    financials: FinancialAssumptions
    proposal: ProposalClaim
