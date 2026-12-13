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


if __name__ == "__main__":
    unittest.main()
