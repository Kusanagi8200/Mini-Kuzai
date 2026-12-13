"""CPU-only validation of immutable, public Mini-Kuzai scientific evidence."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / "reports/assistant-results/history"


def published(name: str) -> dict:
    path = HISTORY / name
    if path.is_symlink() or not path.is_file():
        raise RuntimeError("Required immutable public report missing")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise RuntimeError("Invalid immutable public report")
    return data


class PublicEvidenceTests(unittest.TestCase):
    def test_01_v81_window_closed(self):
        report = published("PHASE03-SMOLTALK-V81-FINAL-CLOSURE-001.json")
        metrics = report["metrics"]
        self.assertEqual(report["step_id"], "PHASE03-SMOLTALK-V81-FINAL-CLOSURE-001")
        self.assertEqual(metrics["V81_FINAL_PASS"], 1)
        self.assertEqual(metrics["V81_FINAL_WINDOW_CLOSED"], 1)
        self.assertEqual(metrics["V81_FINAL_FURTHER_TRAINING_AUTHORIZED"], 0)
        self.assertEqual(metrics["V81_FINAL_STEPS"], 136)
        self.assertEqual(metrics["V81_FINAL_EXPOSURE"], 1181302)
        self.assertEqual(metrics["V81_FINAL_BLIND_ACCESS"], 0)

    def test_02_v82_post_continuation(self):
        report = published(
            "PHASE03-SMOLTALK-V82-POST-CONTINUATION-CONTEXT-ORDER-REPLICATION-001.json"
        )
        metrics = report["metrics"]
        self.assertEqual(metrics["V82_PASS"], 1)
        self.assertEqual(metrics["V82_BASELINE_REPLAY_PASS"], 1)
        self.assertEqual(metrics["V82_BASELINE_PRED_CHANGED"], 5)
        self.assertEqual(metrics["V82_FINAL_PRED_CHANGED"], 38)
        self.assertEqual(metrics["V82_BLIND_ACCESS"], 0)
        self.assertEqual(metrics["TRAINING_STARTED"], 0)

    def test_03_v83_scientific_closure(self):
        report = published(
            "PHASE03-SMOLTALK-V83-POST-V81-REFITTED-COORDINATE-CONTEXT-ORDER-001.json"
        )
        metrics = report["metrics"]
        self.assertEqual(metrics["V83_PASS"], 1)
        self.assertEqual(metrics["V83_OLD_REPLAY_PASS"], 1)
        self.assertEqual(metrics["V83_OLD_PRED_CHANGED"], 38)
        self.assertEqual(metrics["V83_REFIT_PRED_CHANGED"], 34)
        self.assertEqual(metrics["V83_BLIND_ACCESS"], 0)
        self.assertEqual(metrics["TRAINING_STARTED"], 0)
        self.assertFalse(report["training_authorized"])

    def test_04_v83_public_final_receipt(self):
        path = ROOT / "automation/dev-flow/receipts/V83-final.json"
        self.assertFalse(path.is_symlink())
        receipt = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(receipt["step"], "V83")
        self.assertEqual(receipt["status"], "PUBLISHED")

    def test_05_local_recovery_report_does_not_claim_historical_sha_pin(self):
        report = published("PHASE03-SMOLTALK-FHC2-INTEGRITY-20261213-001.json")
        metrics = report["metrics"]
        self.assertEqual(metrics["REPRISE_PASS"], 1)
        self.assertEqual(metrics["REPRISE_HASHES_STABLE"], 1)
        self.assertEqual(metrics["REPRISE_SHA256_PINNED"], 0)
        self.assertEqual(metrics["REPRISE_BLIND_ACCESS"], 0)
        self.assertEqual(metrics["TRAINING_STARTED"], 0)

    def test_06_v84_start_published_without_scientific_final(self):
        request_path = ROOT / "automation/dev-flow/requests/V84-start.json"
        receipt_path = ROOT / "automation/dev-flow/receipts/V84-start.json"
        for path in (request_path, receipt_path):
            self.assertTrue(path.is_file())
            self.assertFalse(path.is_symlink())

        request = json.loads(request_path.read_text(encoding="utf-8"))
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        self.assertEqual(request, {
            "schema_version": 1, "command": "START-DEV-FLOW", "step": "V84"
        })
        self.assertEqual(receipt["schema_version"], 1)
        self.assertEqual(receipt["command"], "START-DEV-FLOW")
        self.assertEqual(receipt["step"], "V84")
        self.assertEqual(receipt["status"], "PUBLISHED")
        self.assertEqual(
            receipt["github_url"],
            "https://github.com/Kusanagi8200/Mini-Kuzai/discussions/22",
        )
        for relative in (
            "automation/dev-flow/requests/V84-final.json",
            "automation/dev-flow/receipts/V84-final.json",
        ):
            path = ROOT / relative
            self.assertFalse(path.exists() or path.is_symlink())

    def test_07_v84_proposed_protocol_preserves_scientific_gate(self):
        path = ROOT / "phases/MINI-KUZAI-PHASE-03-V84-CROSS-COORDINATE-FLIP-SET-STABILITY-001.md"
        self.assertTrue(path.is_file())
        self.assertFalse(path.is_symlink())
        protocol = path.read_text(encoding="utf-8")
        for required in (
            "PROPOSED FOR REVIEW",
            "SCIENTIFIC EXECUTION NOT AUTHORIZED",
            "34 context-order prediction changes",
            "38 and 34",
            "9,170 lexical positions",
            "START-DEV-FLOW",
            "checkpoint",
            "BLIND access --> 0",
            "No optimizer step",
            "FINAL-DEV-FLOW V84",
        ):
            self.assertIn(required, protocol)

    def test_08_v84_public_aggregate_baselines_are_consistent(self):
        v81 = published("PHASE03-SMOLTALK-V81-FINAL-CLOSURE-001.json")["metrics"]
        v82 = published(
            "PHASE03-SMOLTALK-V82-POST-CONTINUATION-CONTEXT-ORDER-REPLICATION-001.json"
        )["metrics"]
        v83 = published(
            "PHASE03-SMOLTALK-V83-POST-V81-REFITTED-COORDINATE-CONTEXT-ORDER-001.json"
        )["metrics"]
        self.assertEqual(v81["V81_FINAL_WINDOW_CLOSED"], 1)
        self.assertEqual(v81["V81_FINAL_FURTHER_TRAINING_AUTHORIZED"], 0)
        self.assertEqual(v82["V82_FINAL_PRED_CHANGED"], 38)
        self.assertEqual(v83["V83_OLD_PRED_CHANGED"], 38)
        self.assertEqual(v83["V83_REFIT_PRED_CHANGED"], 34)
        self.assertEqual(v83["V83_VAL_LEXICAL"], 9170)
        self.assertEqual(v83["V83_REFIT_PERTURBED_PREFIXES"], 9062)
        self.assertEqual(v83["V83_REFIT_UNCHANGED_PREFIXES"], 108)
        self.assertEqual(v83["V83_BLIND_ACCESS"], 0)
        self.assertEqual(v83["TRAINING_STARTED"], 0)

    def test_09_v84_flip_overlap_bounds_do_not_claim_observed_overlap(self):
        import importlib.util
        path = ROOT / "tools/v84_public_flip_set_math.py"
        spec = importlib.util.spec_from_file_location("v84_public_math", path)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(mod.overlap_bounds(), (0, 34))
        self.assertEqual(
            mod.overlap_bounds(old=38, refit=34, total=40), (32, 34)
        )

    def test_10_v84_valid_aggregate_partitions(self):
        import importlib.util
        path = ROOT / "tools/v84_public_flip_set_math.py"
        spec = importlib.util.spec_from_file_location("v84_public_math", path)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for both, old_only, refit_only, neither in (
            (0, 38, 34, 9098),
            (34, 4, 0, 9132),
            (16, 22, 18, 9114),
        ):
            result = mod.validate_partition(
                both=both, old_only=old_only,
                refit_only=refit_only, neither=neither,
            )
            self.assertEqual(result["population"], 9170)
            self.assertEqual(result["old_total"], 38)
            self.assertEqual(result["refit_total"], 34)

    def test_11_v84_rejects_inconsistent_or_boolean_counts(self):
        import importlib.util
        path = ROOT / "tools/v84_public_flip_set_math.py"
        spec = importlib.util.spec_from_file_location("v84_public_math", path)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for values in (
            dict(both=35, old_only=3, refit_only=-1, neither=9133),
            dict(both=34, old_only=4, refit_only=0, neither=9131),
            dict(both=True, old_only=37, refit_only=33, neither=9099),
            dict(both=0, old_only=38, refit_only=35, neither=9097),
        ):
            with self.assertRaises(ValueError):
                mod.validate_partition(**values)
        with self.assertRaises(ValueError):
            mod.overlap_bounds(old=38, refit=34, total=-1)

    def test_12_v84_cpu_helper_cannot_read_checkpoints_or_train(self):
        source = (ROOT / "tools/v84_public_flip_set_math.py").read_text(encoding="utf-8")
        for forbidden in (
            "import torch", "torch.load(", "torch.save(",
            "optimizer.step(", "scheduler.step(", "import mini_kuzai",
            "load_blind(", "build_blind(", "open(", "read_text(",
            "git push", "git commit", "subprocess",
        ):
            self.assertNotIn(forbidden, source)



if __name__ == "__main__":
    unittest.main()
