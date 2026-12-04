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

    def test_c1_requires_all_three_floor_artifacts(self):
        with self.assertRaises(EvidenceAnalysisError):
            analyze_c1_floors({0.25: {"paired_runs": []}}, resamples=10)


if __name__ == "__main__":
    unittest.main(verbosity=2)
