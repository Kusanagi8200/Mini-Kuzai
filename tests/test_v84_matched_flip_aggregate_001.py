"""Public CPU-only synthetic V84 matched flip-set regression tests."""
from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import v84_matched_flip_aggregate as A  # noqa: E402


class V84AggregateTests(unittest.TestCase):
    def generate(self) -> dict[str, int]:
        counts = A.empty_counts()
        for offset in range(0, 9170, 32):
            indices = list(range(offset, min(offset + 32, 9170)))
            A.update_counts(
                counts,
                old_pred=[i < 38 for i in indices],
                refit_pred=[10 <= i < 44 for i in indices],
                old_sign=[i < 38 for i in indices],
                refit_sign=[5 <= i < 39 for i in indices],
                old_boundary=[1e-4] * len(indices),
                refit_boundary=[1e-3] * len(indices),
            )
        return A.finalize_counts(counts)

    def test_01_independent_prediction_and_sign_partitions(self):
        data = self.generate()
        self.assertEqual(data["COUNT"], 9170)
        self.assertEqual(
            tuple(data[f"PRED_{k}"] for k in A.CELLS),
            (28, 10, 6, 9126),
        )
        self.assertEqual(
            tuple(data[f"SIGN_{k}"] for k in A.CELLS),
            (33, 5, 1, 9131),
        )

    def test_02_inclusive_prespecified_cumulative_bands(self):
        data = self.generate()
        self.assertEqual(
            [data[f"PRED_OLD_WITHIN_{label}"] for _, label in A.THRESHOLDS],
            [0, 38, 38],
        )
        self.assertEqual(
            [data[f"PRED_REFIT_WITHIN_{label}"] for _, label in A.THRESHOLDS],
            [0, 0, 34],
        )
        self.assertEqual(
            [data[f"PRED_BOTH_WITHIN_{label}"] for _, label in A.THRESHOLDS],
            [0, 0, 28],
        )
        self.assertEqual(
            [data[f"SIGN_BOTH_WITHIN_{label}"] for _, label in A.THRESHOLDS],
            [0, 0, 33],
        )

    def test_03_reject_boolean_and_nonfinite_margins(self):
        for margin in (float("nan"), math.inf, -0.1, True):
            with self.subTest(margin=margin):
                with self.assertRaises(ValueError):
                    A.update_counts(
                        A.empty_counts(),
                        old_pred=[True], refit_pred=[False],
                        old_sign=[True], refit_sign=[False],
                        old_boundary=[margin], refit_boundary=[0.0],
                    )

    def test_04_reject_non_boolean_or_mismatched_events(self):
        for old_pred, refit_pred in (([1], [False]), ([True], [])):
            with self.assertRaises(ValueError):
                A.update_counts(
                    A.empty_counts(),
                    old_pred=old_pred, refit_pred=refit_pred,
                    old_sign=[True], refit_sign=[False],
                    old_boundary=[0.0], refit_boundary=[0.0],
                )

    def test_05_reject_overlong_or_empty_batches(self):
        for n in (0, 33):
            with self.assertRaises(ValueError):
                A.update_counts(
                    A.empty_counts(),
                    old_pred=[False] * n,
                    refit_pred=[False] * n,
                    old_sign=[False] * n,
                    refit_sign=[False] * n,
                    old_boundary=[0.0] * n,
                    refit_boundary=[0.0] * n,
                )

    def test_06_reject_invalid_partition_or_incomplete_coverage(self):
        result = self.generate()
        result["PRED_BOTH"] += 1
        with self.assertRaises(ValueError):
            A.finalize_counts(result)
        with self.assertRaises(ValueError):
            A.finalize_counts(A.empty_counts())

    def test_07_reject_threshold_monotonicity_failure(self):
        result = self.generate()
        result["PRED_OLD_WITHIN_1E5"] = 39
        with self.assertRaises(ValueError):
            A.finalize_counts(result)

    def test_08_reject_unapproved_counter_schema(self):
        counts = A.empty_counts()
        counts["TRAINING_STARTED"] = 1
        with self.assertRaises(ValueError):
            A.update_counts(
                counts, old_pred=[False], refit_pred=[False],
                old_sign=[False], refit_sign=[False],
                old_boundary=[1.0], refit_boundary=[1.0],
            )

    def test_09_output_deterministic_without_per_position_storage(self):
        self.assertEqual(self.generate(), self.generate())
        self.assertFalse(
            any(isinstance(v, (list, tuple, dict)) for v in self.generate().values())
        )


if __name__ == "__main__":
    unittest.main()
