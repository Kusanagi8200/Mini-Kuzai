"""V84 scientific GOGIT projection tests; synthetic, CPU-only, no checkpoints."""
from __future__ import annotations

import ast
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
import v84_matched_flip_aggregate as A  # noqa: E402

AUDIT = TOOLS / "public-audits/phase03_v84_scientific_aggregate_001.py"
GOGIT = TOOLS / "gogit_public.py"
SCIENTIFIC = TOOLS / "v84_matched_flip_set_control.py"

spec = importlib.util.spec_from_file_location("v84_projection_test", AUDIT)
if spec is None or spec.loader is None:
    raise RuntimeError("V84 public producer cannot be loaded")
producer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(producer)


def synthetic() -> dict[str, int]:
    counts = A.empty_counts()
    for offset in range(0, 9170, 32):
        idx = list(range(offset, min(offset + 32, 9170)))
        A.update_counts(
            counts,
            old_pred=[i < 38 for i in idx],
            refit_pred=[10 <= i < 44 for i in idx],
            old_sign=[i < 38 for i in idx],
            refit_sign=[5 <= i < 39 for i in idx],
            old_boundary=[1e-4] * len(idx),
            refit_boundary=[1e-3] * len(idx),
        )
    return A.finalize_counts(counts)


def gogit_keys() -> set[str]:
    tree = ast.parse(GOGIT.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "METRIC_KEYS"
            for target in node.targets
        ):
            return ast.literal_eval(node.value)
    raise AssertionError("GOGIT public key allowlist missing")


class V84PublicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.aggregate = synthetic()

    def test_01_exact_30_public_numeric_metrics(self):
        result = producer.public_metrics(self.aggregate)
        self.assertEqual(len(result), 30)
        self.assertEqual(set(result), set(producer.PUBLIC_KEYS))
        self.assertTrue(all(type(value) is int and 0 <= value <= 100000000
                            for value in result.values()))
        self.assertEqual(
            (result["SEMANTIC_VALIDATION_COMPLETE"], result["TRAINING_AUTHORIZED"],
             result["TRAINING_STARTED"], result["V84_PASS"], result["V84_BLIND_ACCESS"]),
            (0, 0, 0, 1, 0),
        )
        self.assertEqual(result["V84_VAL_LEXICAL"], 9170)

    def test_02_independent_event_partitions_projected(self):
        result = producer.public_metrics(self.aggregate)
        self.assertEqual(
            (result["V84_PRED_BOTH"], result["V84_PRED_OLD_ONLY"],
             result["V84_PRED_REFIT_ONLY"]), (28, 10, 6),
        )
        self.assertEqual(
            (result["V84_SIGN_BOTH"], result["V84_SIGN_OLD_ONLY"],
             result["V84_SIGN_REFIT_ONLY"]), (33, 5, 1),
        )
        self.assertNotIn("V84_PRED_NEITHER", result)
        self.assertNotIn("V84_SIGN_NEITHER", result)
        self.assertEqual(9170 - 28 - 10 - 6, self.aggregate["PRED_NEITHER"])
        self.assertEqual(9170 - 33 - 5 - 1, self.aggregate["SIGN_NEITHER"])

    def test_03_both_arm_threshold_not_single_arm(self):
        result = producer.public_metrics(self.aggregate)
        self.assertEqual(
            [result[f"V84_PRED_BOTH_WITHIN_{l}"] for l in producer.LABELS],
            [0, 0, 28],
        )
        self.assertEqual(
            [result[f"V84_SIGN_BOTH_WITHIN_{l}"] for l in producer.LABELS],
            [0, 0, 33],
        )

    def test_04_reject_missing_or_unauthorized_per_position_fields(self):
        for extra in ({"PRIVATE_TOKEN": 1}, {"PRED_POSITIONS": [1, 2]}):
            data = dict(self.aggregate, **extra)
            with self.assertRaises(ValueError):
                producer.public_metrics(data)
        data = dict(self.aggregate)
        data.pop("PRED_BOTH")
        with self.assertRaises(ValueError):
            producer.public_metrics(data)

    def test_05_reject_corrupt_partition_and_non_numeric_values(self):
        data = dict(self.aggregate)
        data["PRED_BOTH"] += 1
        with self.assertRaises(ValueError):
            producer.public_metrics(data)
        data = dict(self.aggregate)
        data["PRED_BOTH"] = True
        with self.assertRaises((ValueError, TypeError)):
            producer.public_metrics(data)

    def test_06_all_public_keys_registered_in_gogit(self):
        self.assertTrue(set(producer.PUBLIC_KEYS) <= gogit_keys())
        script = GOGIT.read_text(encoding="utf-8")
        self.assertIn('return SOURCE_PHASE03_V84_SCIENCE', script)
        self.assertIn(
            'if tracked == "tools/public-audits/phase03_v84_scientific_aggregate_001.py":',
            script,
        )
        self.assertIn('"tools/public-audits/phase03_v84_scientific_aggregate_001.py": 3600', script)

    def test_07_scientific_producer_does_not_load_model_at_import(self):
        source = AUDIT.read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in tree.body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                imports = (
                    [alias.name for alias in node.names]
                    if isinstance(node, ast.Import) else [node.module]
                )
                self.assertNotIn("torch", imports)
        self.assertIn("source.compute()", source)
        self.assertNotIn("torch.save(", source)
        self.assertNotIn("git push", source)
        self.assertNotIn("checkpoint-last.pt", source)

    def test_08_unauthorized_execution_still_fails_closed(self):
        permit = ROOT / "automation/science/authorizations/V84-execute.json"
        if permit.exists() or permit.is_symlink():
            self.skipTest("Approved transition uses static permit validation instead")
        proc = subprocess.run(
            [sys.executable, str(AUDIT)],
            cwd=ROOT, capture_output=True, text=True, timeout=10, check=False,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("no approved permit", proc.stderr)
        self.assertNotIn(producer.MARKER, proc.stdout)

    def test_09_current_review_state_does_not_grant_authorization(self):
        review = json.loads((
            ROOT / "reviews/v84-readonly-execution-authorization/REVIEW-001.json"
        ).read_text(encoding="utf-8"))
        self.assertEqual(review["status"], "REVIEW_PENDING_NOT_APPROVED")
        self.assertIs(review["authorization_granted"], False)
        self.assertIs(review["scientific_execution_started"], False)


    def test_10_real_loader_path_and_gogit_parser_with_synthetic_only(self):
        import contextlib
        import io
        import tempfile
        from unittest.mock import patch

        # The surrogate source imports no Torch and never touches checkpoints.
        # Verify the same by-path loader used by the actual public audit.
        with tempfile.TemporaryDirectory(prefix="v84-synthetic-loader-") as tmp:
            surrogate = Path(tmp) / "synthetic_science.py"
            surrogate.write_text(
                "def compute():\\n"
                "    import sys\\n"
                + "    assert " + repr(str(TOOLS)) + " in sys.path\\n"
                + "    return " + repr(self.aggregate) + "\\n",
                encoding="utf-8",
            )
            stdout = io.StringIO()
            saved_path = sys.path[:]
            try:
                sys.path[:] = [p for p in sys.path if p != str(TOOLS)]
                with patch.object(producer, "CONTROL", surrogate):
                    with contextlib.redirect_stdout(stdout):
                        producer.main()
            finally:
                sys.path[:] = saved_path

        output = stdout.getvalue()
        self.assertEqual(output.count(producer.MARKER), 1)
        spec = importlib.util.spec_from_file_location("v84_gogit_parser_test", GOGIT)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        parser = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(parser)
        self.assertEqual(
            parser.numeric_metrics(output),
            producer.public_metrics(self.aggregate),
        )
        self.assertEqual(len(output.strip().splitlines()), 31)

    def test_11_reject_non_numeric_and_extra_marker_in_gogit(self):
        spec = importlib.util.spec_from_file_location("v84_gogit_rejection_test", GOGIT)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        parser = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(parser)
        for malformed in (
            producer.MARKER + "\\nPRIVATE_TOKEN: 3\\n",
            producer.MARKER + "\\nV84_PASS: true\\n",
            producer.MARKER + "\\n" + producer.MARKER + "\\n",
        ):
            with self.subTest(malformed=malformed):
                with self.assertRaises(RuntimeError):
                    parser.numeric_metrics(malformed)


if __name__ == "__main__":
    unittest.main()
