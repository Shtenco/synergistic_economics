import unittest

from analyze_scce_stage_c_evidence import (
    EvidenceAnalysisError,
    analyze_c1_floors,
    analyze_c2,
    paired_bootstrap_summary,
    percentile,
)


class PairedBootstrapEvidenceTests(unittest.TestCase):
    def test_percentile_interpolates_between_observations(self):
        self.assertEqual(percentile([0, 10], 0.25), 2.5)

    def test_paired_bootstrap_is_reproducible(self):
        first = paired_bootstrap_summary([-1.0, 0.0, 1.0], resamples=500, seed=7)
        second = paired_bootstrap_summary([-1.0, 0.0, 1.0], resamples=500, seed=7)
        self.assertEqual(first, second)
        self.assertEqual(first["mean"], 0.0)
        self.assertEqual(first["n"], 3)

    def test_non_finite_bootstrap_values_are_rejected(self):
        with self.assertRaises(EvidenceAnalysisError):
            paired_bootstrap_summary([0.0, float("nan")], resamples=10)
        with self.assertRaises(EvidenceAnalysisError):
            percentile([0.0, 1.0], float("nan"))

    def test_c2_requires_matched_market_seed(self):
        data = {
            "paired_runs": [
                {"economic_policy": "market", "household_policy": "proportional",
                 "seed": 1, "current_overall_fulfilment": 0.5},
                {"economic_policy": "cellular", "household_policy": "proportional",
                 "seed": 1, "current_overall_fulfilment": 0.4},
            ]
        }
        # The first required metric is present in both rows; the remaining
        # metrics are deliberately absent and must fail closed.
        with self.assertRaises(EvidenceAnalysisError):
            analyze_c2(data, resamples=10)

    def test_c2_computes_seed_paired_difference_against_market(self):
        from analyze_scce_stage_c_evidence import C2_METRICS
        rows = []
        for seed in (1, 2):
            market = {"economic_policy": "market", "household_policy": "proportional",
                      "seed": seed}
            cellular = {"economic_policy": "cellular", "household_policy": "proportional",
                        "seed": seed}
            for metric in C2_METRICS:
                market[metric] = 0.5
                cellular[metric] = 0.4
            rows.extend((market, cellular))
        result = analyze_c2({"paired_runs": rows}, resamples=100, seed=9)
        summary = result["results"]["proportional"]["cellular"]["metrics_minus_market"]
        self.assertAlmostEqual(summary["current_overall_fulfilment"]["mean"], -0.1)
        self.assertEqual(summary["current_overall_fulfilment"]["n"], 2)

    def test_row_index_rejects_non_object_and_unhashable_keys(self):
        from analyze_scce_stage_c_evidence import _row_index
        with self.assertRaises(EvidenceAnalysisError):
            _row_index([None], ("economic_policy",))
        with self.assertRaises(EvidenceAnalysisError):
            _row_index([{"economic_policy": []}], ("economic_policy",))

    def test_c2_requires_identical_seed_sets_across_regimes(self):
        from analyze_scce_stage_c_evidence import C2_METRICS
        rows = []
        for seed in (1, 2):
            market = {"economic_policy": "market", "household_policy": "proportional", "seed": seed}
            cellular = {"economic_policy": "cellular", "household_policy": "proportional", "seed": seed}
            for metric in C2_METRICS:
                market[metric] = 0.5
                cellular[metric] = 0.4
            rows.extend((market, cellular))
        rows = [row for row in rows if not (
            row["economic_policy"] == "cellular" and row["seed"] == 2
        )]
        with self.assertRaises(EvidenceAnalysisError):
            analyze_c2({"paired_runs": rows}, resamples=10)

    def test_c2_rejects_non_numeric_metric(self):
        from analyze_scce_stage_c_evidence import C2_METRICS
        rows = []
        for seed in (1, 2):
            market = {"economic_policy": "market", "household_policy": "proportional", "seed": seed}
            cellular = {"economic_policy": "cellular", "household_policy": "proportional", "seed": seed}
            for metric in C2_METRICS:
                market[metric] = 0.5
                cellular[metric] = 0.4
            cellular["current_overall_fulfilment"] = "not-a-number"
            rows.extend((market, cellular))
        with self.assertRaises(EvidenceAnalysisError):
            analyze_c2({"paired_runs": rows}, resamples=10)

    def test_c1_rejects_missing_seed_even_if_other_pairs_exist(self):
        floor_data = {}
        for floor in (0.25, 0.50, 0.75):
            rows = []
            for regime in ("market", "cellular"):
                for policy in ("proportional", "floor_priority"):
                    for seed in (1, 2):
                        if regime == "cellular" and policy == "floor_priority" and seed == 2:
                            continue
                        row = {
                            "economic_policy": regime, "household_policy": policy,
                            "seed": seed, "lower_decile_household_essential_fulfilment": 0.5,
                            "essential_fulfilment_gini": 0.2,
                            "minimum_household_essential_fulfilment": 0.4,
                            "worst_period_minimum_household_essential_fulfilment": 0.3,
                        }
                        rows.append(row)
            floor_data[floor] = {"essential_floor_fraction": floor, "paired_runs": rows}
        with self.assertRaises(EvidenceAnalysisError):
            analyze_c1_floors(floor_data, resamples=10, matched_seeds=(1, 2))

    def test_c1_requires_all_three_floor_artifacts(self):
        with self.assertRaises(EvidenceAnalysisError):
            analyze_c1_floors({0.25: {"paired_runs": []}}, resamples=10)


if __name__ == "__main__":
    unittest.main(verbosity=2)
