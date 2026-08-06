#!/usr/bin/env python3
"""
CloudCase CLI — v0.1

Usage:
    python cli.py examples/sample_proposal.json
    python cli.py examples/sample_proposal.json --json
"""
import sys
import json
import argparse
from dataclasses import fields

from cloudcase.models import (
    AssessmentInputs, OnPremInputs, CloudInputs, MigrationInputs,
    FinancialAssumptions, ProposalClaim, DiscountAssumption, SqlServerInputs,
)
from cloudcase import engine, report


def _build_dataclass(cls, data):
    if data is None:
        return None
    kwargs = {}
    for f in fields(cls):
        if f.name in data:
            kwargs[f.name] = data[f.name]
    return cls(**kwargs)


def load_inputs(path: str) -> AssessmentInputs:
    with open(path) as f:
        raw = json.load(f)

    onprem = _build_dataclass(OnPremInputs, raw["onprem"])

    cloud_raw = dict(raw["cloud"])
    if cloud_raw.get("discount"):
        cloud_raw["discount"] = _build_dataclass(DiscountAssumption, cloud_raw["discount"])
    if cloud_raw.get("sql_server"):
        cloud_raw["sql_server"] = _build_dataclass(SqlServerInputs, cloud_raw["sql_server"])
    cloud = _build_dataclass(CloudInputs, cloud_raw)

    migration = _build_dataclass(MigrationInputs, raw["migration"])
    financials = _build_dataclass(FinancialAssumptions, raw.get("financials", {}))
    proposal = _build_dataclass(ProposalClaim, raw["proposal"])

    return AssessmentInputs(
        onprem=onprem, cloud=cloud, migration=migration,
        financials=financials, proposal=proposal,
    )


def main():
    parser = argparse.ArgumentParser(description="Run an independent CloudCase assessment.")
    parser.add_argument("input_file", help="Path to a JSON proposal input file")
    parser.add_argument("--json", action="store_true", help="Output raw JSON instead of a text summary")
    args = parser.parse_args()

    inputs = load_inputs(args.input_file)
    result = engine.run_assessment(inputs)

    if args.json:
        print(report.to_json(result))
    else:
        print(report.to_text(result))


if __name__ == "__main__":
    main()
