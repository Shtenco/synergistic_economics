"""Reproduce paired-bootstrap summaries for SCCE Stage-C evidence JSON.

Uses only the Python standard library. Input JSON files are the artifacts
uploaded by prototype-validation.yml; this script does not rerun simulations.
"""
from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path
from typing import Iterable, Mapping, Sequence

C2_METRICS = (
    "current_overall_fulfilment",
    "current_essential_fulfilment",
    "current_care_fulfilment",
    "current_food_fulfilment",
    "cumulative_lower_decile_current_essential_fulfilment",
    "cumulative_household_essential_gini",
    "fixed_price_final_consumption_index",
    "fixed_price_gross_output_index",
    "total_coordination_hours",
)
C1_METRICS = (
    "lower_decile_household_essential_fulfilment",
    "essential_fulfilment_gini",
    "minimum_household_essential_fulfilment",
    "worst_period_minimum_household_essential_fulfilment",
)
FLOOR_FILES = (0.25, 0.50, 0.75)


class EvidenceAnalysisError(ValueError):
    """Raised when paired experiment evidence is incomplete or inconsistent."""


def percentile(values: Sequence[float], probability: float) -> float:
    if not values:
        raise EvidenceAnalysisError("percentile requires at least one value")
    if not math.isfinite(probability) or not 0.0 <= probability <= 1.0:
        raise EvidenceAnalysisError("probability must be finite and in [0, 1]")
    try:
        ordered = [float(x) for x in values]
    except (TypeError, ValueError, OverflowError) as exc:
        raise EvidenceAnalysisError("percentile values must be numeric") from exc
    if any(not math.isfinite(x) for x in ordered):
        raise EvidenceAnalysisError("percentile values must be finite")
    ordered.sort()
    position = (len(ordered) - 1) * probability
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] * (1.0 - fraction) + ordered[upper] * fraction


def paired_bootstrap_summary(
    differences: Sequence[float],
    *,
    resamples: int = 20_000,
    seed: int = 20261204,
) -> dict[str, float | int]:
    if len(differences) < 2:
        raise EvidenceAnalysisError("at least two paired differences are required")
    if type(resamples) is not int or resamples < 1:
        raise EvidenceAnalysisError("resamples must be a positive integer")
    if type(seed) is not int or seed < 0:
        raise EvidenceAnalysisError("seed must be a non-negative integer")
    try:
        values = [float(x) for x in differences]
    except (TypeError, ValueError, OverflowError) as exc:
        raise EvidenceAnalysisError("paired differences must be numeric") from exc
    if any(not math.isfinite(x) for x in values):
        raise EvidenceAnalysisError("paired differences must be finite")
    rng = random.Random(seed)
    n = len(values)
    means = [
        sum(values[rng.randrange(n)] for _ in range(n)) / n
        for _ in range(resamples)
    ]
    return {
        "n": n,
        "mean": sum(values) / n,
        "ci95_low": percentile(means, 0.025),
        "ci95_high": percentile(means, 0.975),
        "resamples": resamples,
        "seed": seed,
    }


def _load_json(path: str | Path) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise EvidenceAnalysisError(f"cannot load evidence JSON: {path}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("paired_runs"), list):
        raise EvidenceAnalysisError(f"evidence has no paired_runs array: {path}")
    return data


def _row_index(rows: Sequence[Mapping], keys: tuple[str, ...]) -> dict[tuple, Mapping]:
    result = {}
    for position, row in enumerate(rows):
        if not isinstance(row, Mapping):
            raise EvidenceAnalysisError(f"paired row {position} must be an object")
        try:
            key = tuple(row[name] for name in keys)
        except KeyError as exc:
            raise EvidenceAnalysisError(f"paired row is missing {exc.args[0]}") from exc
        for name, value in zip(keys, key):
            if name in {"economic_policy", "household_policy"}:
                if not isinstance(value, str) or not value.strip():
                    raise EvidenceAnalysisError(f"paired row {name} must be a non-empty string")
            if name == "seed" and (type(value) is not int or value < 1):
                raise EvidenceAnalysisError("paired row seed must be a positive integer")
        try:
            hash(key)
        except TypeError as exc:
            raise EvidenceAnalysisError("paired evidence keys must be scalar and hashable") from exc
        if key in result:
            raise EvidenceAnalysisError(f"duplicate paired evidence key: {key}")
        result[key] = row
    return result


def _metric_value(row: Mapping, metric: str) -> float:
    try:
        value = float(row[metric])
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise EvidenceAnalysisError(f"missing or invalid metric: {metric}") from exc
    if not math.isfinite(value):
        raise EvidenceAnalysisError(f"metric must be finite: {metric}")
    return value


def analyze_c2(
    data: Mapping,
    *,
    resamples: int = 20_000,
    seed: int = 20261204,
) -> dict:
    rows = data.get("paired_runs")
    if not isinstance(rows, list) or not rows:
        raise EvidenceAnalysisError("C2 evidence must contain paired_runs")
    index = _row_index(rows, ("economic_policy", "household_policy", "seed"))
    regimes = sorted({row.get("economic_policy") for row in rows if isinstance(row, Mapping)})
    household_rules = sorted({row.get("household_policy") for row in rows if isinstance(row, Mapping)})
    if "market" not in regimes:
        raise EvidenceAnalysisError("C2 evidence requires the Market reference regime")
    output = {}
    counter = 0
    for household_rule in household_rules:
        output[household_rule] = {}
        market_seeds = {
            key[2] for key in index
            if key[0] == "market" and key[1] == household_rule
        }
        if len(market_seeds) < 2:
            raise EvidenceAnalysisError(f"insufficient Market seeds for {household_rule}")
        for regime in regimes:
            if regime == "market":
                continue
            regime_seeds = {
                key[2] for key in index
                if key[0] == regime and key[1] == household_rule
            }
            if regime_seeds != market_seeds:
                missing = sorted(market_seeds - regime_seeds)
                extra = sorted(regime_seeds - market_seeds)
                raise EvidenceAnalysisError(
                    f"unmatched C2 seed set for {regime}/{household_rule}; "
                    f"missing={missing}, extra={extra}"
                )
            matched = sorted(market_seeds)
            metrics = {}
            for metric in C2_METRICS:
                differences = [
                    _metric_value(index[(regime, household_rule, s)], metric)
                    - _metric_value(index[("market", household_rule, s)], metric)
                    for s in matched
                ]
                metrics[metric] = paired_bootstrap_summary(
                    differences, resamples=resamples, seed=seed + counter
                )
                counter += 1
            output[household_rule][regime] = {
                "matched_seeds": matched,
                "metrics_minus_market": metrics,
            }
    return {
        "method": "paired percentile bootstrap over seed-level differences",
        "resamples": resamples,
        "base_seed": seed,
        "results": output,
    }


def analyze_c1_floors(
    floor_data: Mapping[float, Mapping],
    *,
    resamples: int = 20_000,
    seed: int = 20261204,
    matched_seeds: Sequence[int] = tuple(range(1, 21)),
) -> dict:
    if not isinstance(floor_data, Mapping) or set(floor_data) != set(FLOOR_FILES):
        raise EvidenceAnalysisError("C1 evidence must include floor fractions 0.25, 0.50 and 0.75")
    expected = tuple(matched_seeds)
    if (
        len(expected) < 2
        or any(type(value) is not int or value < 1 for value in expected)
        or len(set(expected)) != len(expected)
    ):
        raise EvidenceAnalysisError("matched seeds must be at least two unique positive integers")
    output = {}
    counter = 0
    expected_regimes = None
    for floor in FLOOR_FILES:
        data = floor_data[floor]
        if (
            not isinstance(data, Mapping)
            or not isinstance(data.get("paired_runs"), list)
            or not data["paired_runs"]
        ):
            raise EvidenceAnalysisError(f"C1 floor {floor} has no non-empty paired_runs array")
        try:
            observed_floor = float(data.get("essential_floor_fraction", -1))
        except (TypeError, ValueError, OverflowError) as exc:
            raise EvidenceAnalysisError(f"invalid floor metadata for {floor}") from exc
        if not math.isfinite(observed_floor) or abs(observed_floor - floor) > 1e-12:
            raise EvidenceAnalysisError(f"floor metadata does not match {floor}")
        index = _row_index(
            data["paired_runs"],
            ("economic_policy", "household_policy", "seed"),
        )
        output[str(floor)] = {}
        regimes = sorted({row.get("economic_policy") for row in data["paired_runs"] if isinstance(row, Mapping)})
        if expected_regimes is None:
            expected_regimes = set(regimes)
        elif set(regimes) != expected_regimes:
            raise EvidenceAnalysisError("C1 floor artifacts contain different economic regimes")
        for regime in regimes:
            output[str(floor)][regime] = {}
            for policy in ("proportional", "floor_priority"):
                policy_seeds = {
                    key[2] for key in index
                    if key[0] == regime and key[1] == policy
                }
                if policy_seeds != set(expected):
                    raise EvidenceAnalysisError(
                        f"C1 {policy} seed set does not match expected seeds for "
                        f"floor {floor}, regime {regime}"
                    )
            for metric in C1_METRICS:
                differences = [
                    _metric_value(index[(regime, "floor_priority", s)], metric)
                    - _metric_value(index[(regime, "proportional", s)], metric)
                    for s in expected
                ]
                output[str(floor)][regime][metric] = paired_bootstrap_summary(
                    differences, resamples=resamples, seed=seed + counter
                )
                counter += 1
    return {
        "method": "paired percentile bootstrap over floor_priority minus proportional",
        "matched_seeds": list(expected),
        "resamples": resamples,
        "base_seed": seed,
        "results": output,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--c2-json", required=True)
    parser.add_argument("--floor-25-json", required=True)
    parser.add_argument("--floor-50-json", required=True)
    parser.add_argument("--floor-75-json", required=True)
    parser.add_argument("--resamples", type=int, default=20_000)
    parser.add_argument("--seed", type=int, default=20261204)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    c2 = analyze_c2(_load_json(args.c2_json), resamples=args.resamples, seed=args.seed)
    floors = {
        0.25: _load_json(args.floor_25_json),
        0.50: _load_json(args.floor_50_json),
        0.75: _load_json(args.floor_75_json),
    }
    c1 = analyze_c1_floors(floors, resamples=args.resamples, seed=args.seed)
    result = {"stage_c2_a2_vs_market": c2, "stage_c1_floor_sensitivity": c1}
    rendered = json.dumps(result, indent=2, sort_keys=True)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)


if __name__ == "__main__":
    main()
