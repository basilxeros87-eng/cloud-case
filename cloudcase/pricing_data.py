"""
Pricing and licensing reference data — loaded from YAML config files under
cloudcase/data/, not hardcoded in Python.

Why this changed from hardcoded constants: pricing/licensing facts should be
updatable (and audit-reviewable) without touching code, and each fact should
carry its own source metadata (source_tier, source_url, region, verification
date) so findings.py can tag every number it produces with where it came from,
rather than the engine asserting things are "verified" in prose without a
machine-checkable link back to the source.

This module still exposes the same flat names the rest of the codebase already
uses (EGRESS_TIERS, TYPICAL_DISCOUNT_RANGES, etc.) so nothing else had to change
— plus new *_SOURCE_INFO dicts that findings.py-aware code can use to tag
Finding.source_tier / Finding.source_url / Finding.region automatically instead
of hardcoding that metadata a second time at each call site.
"""
import yaml
from pathlib import Path

_DATA_DIR = Path(__file__).parent / "data"


def _load(filename: str) -> dict:
    with open(_DATA_DIR / filename) as f:
        return yaml.safe_load(f)


def _to_tier_list(tiers: list) -> list:
    """Converts YAML tier dicts (with `null` meaning infinity) into the
    (upper_bound_gb, rate_per_gb) tuple list egress.tiered_cost() expects."""
    return [
        (t["upper_bound_gb"] if t["upper_bound_gb"] is not None else float("inf"), t["rate_per_gb"])
        for t in tiers
    ]


# --- Egress pricing ---------------------------------------------------------
_egress_raw = _load("egress_pricing.yaml")

EGRESS_TIERS = {name: _to_tier_list(info["tiers"]) for name, info in _egress_raw["providers"].items()}

EGRESS_SOURCE_INFO = {
    name: {
        "source_tier": info["source_tier"],
        # detail_source_tier: some providers (AWS) have a primary-sourced free-tier amount
        # but secondary-sourced detailed per-GB rates. An earlier version of this loader
        # dropped this field entirely, so the audit trail couldn't distinguish the two —
        # found by external code review, comparing what the YAML promised vs. what the
        # loader actually exposed.
        "detail_source_tier": info.get("detail_source_tier"),
        "source_url": info["source_url"],
        "secondary_source_url": info.get("secondary_source_url"),
        "region": info.get("region"),
        "notes": info.get("notes"),
    }
    for name, info in _egress_raw["providers"].items()
}

# --- Committed-discount ranges ----------------------------------------------
_discount_raw = _load("discount_ranges.yaml")

TYPICAL_DISCOUNT_RANGES = {
    (r["provider"], r["term_years"]): (r["low"], r["high"]) for r in _discount_raw["ranges"]
}
# Per-range source URLs — previously dropped by the loader the same way detail_source_tier
# was dropped for egress, leaving discount findings unable to cite where the range came from.
DISCOUNT_SOURCE_URLS = {
    (r["provider"], r["term_years"]): r["source_url"] for r in _discount_raw["ranges"]
}
DISCOUNT_SOURCE_TIER = _discount_raw["metadata"]["source_tier"]

# --- Migration labor benchmarks ---------------------------------------------
_labor_raw = _load("migration_labor_benchmarks.yaml")

MIGRATION_LABOR_BENCHMARKS = _labor_raw["benchmarks"]
LABOR_BENCHMARK_SOURCE_TIER = _labor_raw["metadata"]["source_tier"]
LABOR_BENCHMARK_SOURCE_URL = _labor_raw["metadata"]["source_urls"][0]

# --- SQL Server licensing rules ---------------------------------------------
_sql_raw = _load("sql_licensing_rules.yaml")

_ahb_flat = _sql_raw["ahb_vcores_per_core_paas"]
AHB_VCORES_PER_CORE = {
    ("enterprise", "general_purpose"): _ahb_flat["enterprise_general_purpose"],
    ("enterprise", "business_critical"): _ahb_flat["enterprise_business_critical"],
    ("standard", "general_purpose"): _ahb_flat["standard_general_purpose"],
    ("standard", "business_critical"): _ahb_flat["standard_business_critical"],
}

AHB_DUAL_USE_MAX_DAYS = _sql_raw["ahb_dual_use_max_days"]
LICENSE_MOBILITY_CONFIRMED_TARGETS = set(_sql_raw["license_mobility_confirmed_targets"])
SQL_LICENSING_SOURCE_TIER = _sql_raw["metadata"]["source_tier"]
SQL_LICENSING_SOURCE_URL = _sql_raw["metadata"]["source_urls"][0]

METHODOLOGY_VERSION = _sql_raw["metadata"]["methodology_version"]
PRICING_SNAPSHOT_DATE = _sql_raw["metadata"]["last_verified"]
