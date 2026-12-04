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
    ordered = [float(x) for x in values]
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
    values = [float(x) for x in differences]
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
    for row in rows:
        try:
            key = tuple(row[name] for name in keys)
        except KeyError as exc:
            raise EvidenceAnalysisError(f"paired row is missing {exc.args[0]}") from exc
        if key in result:
            raise EvidenceAnalysisError(f"duplicate paired evidence key: {key}")
        result[key] = row
    return result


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
    regimes = sorted({row["economic_policy"] for row in rows})
    household_rules = sorted({row["household_policy"] for row in rows})
    if "market" not in regimes:
        raise EvidenceAnalysisError("C2 evidence requires the Market reference regime")
    output = {}
    counter = 0
    for household_rule in household_rules:
        output[household_rule] = {}
        for regime in regimes:
            if regime == "market":
                continue
            matched = sorted(
                key[2] for key in index
                if key[0] == regime and key[1] == household_rule
                and ("market", household_rule, key[2]) in index
            )
            if len(matched) < 2:
                raise EvidenceAnalysisError(
                    f"insufficient matched seeds for {regime}/{household_rule}"
                )
            metrics = {}
            for metric in C2_METRICS:
                try:
                    differences = [
                        float(index[(regime, household_rule, s)][metric])
                        - float(index[("market", household_rule, s)][metric])
                        for s in matched
                    ]
                except KeyError as exc:
                    raise EvidenceAnalysisError(
                        f"missing C2 metric or paired row: {exc.args[0]}"
                    ) from exc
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
    if set(floor_data) != set(FLOOR_FILES):
        raise EvidenceAnalysisError("C1 evidence must include floor fractions 0.25, 0.50 and 0.75")
    expected = tuple(matched_seeds)
    if len(expected) < 2 or len(set(expected)) != len(expected):
        raise EvidenceAnalysisError("matched seed list must contain at least two unique seeds")
    output = {}
    counter = 0
    for floor in FLOOR_FILES:
        data = floor_data[floor]
        if abs(float(data.get("essential_floor_fraction", -1)) - floor) > 1e-12:
            raise EvidenceAnalysisError(f"floor metadata does not match {floor}")
        index = _row_index(
            data["paired_runs"],
            ("economic_policy", "household_policy", "seed"),
        )
        output[str(floor)] = {}
        regimes = sorted({row["economic_policy"] for row in data["paired_runs"]})
        for regime in regimes:
            output[str(floor)][regime] = {}
            for metric in C1_METRICS:
                try:
                    differences = [
                        float(index[(regime, "floor_priority", s)][metric])
                        - float(index[(regime, "proportional", s)][metric])
                        for s in expected
                    ]
                except KeyError as exc:
                    raise EvidenceAnalysisError(
                        f"missing matched C1 row or metric for floor {floor}: {exc.args[0]}"
                    ) from exc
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
