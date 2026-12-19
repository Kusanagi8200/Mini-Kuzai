from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import v85_technical_final as V
import github_discussions_step as S
import dev_flow_worker as D


class TechnicalFinalTests(unittest.TestCase):
    def test_exact_published_evidence_and_editorial(self):
        report, paths = V.verify(ROOT)
        self.assertEqual(report["closure_scope"], "TECHNICAL_ONLY")
        self.assertIs(report["scientific_execution_completed"], False)
        self.assertEqual(report["latest_verified_scientific_step"], "V84")
        self.assertEqual(report["metrics"]["V85_TECHNICAL_CLOSURE_PASS"], 1)
        for key in ("V85_SCIENTIFIC_EXECUTION", "TRAINING_STARTED",
                    "TRAINING_AUTHORIZED", "V85_BLIND_ACCESS",
                    "SEMANTIC_VALIDATION_COMPLETE"):
            self.assertEqual(report["metrics"][key], 0)
        self.assertIn(ROOT / V.EDITORIAL, paths)

    def test_wrong_report_and_altered_projection_are_rejected(self):
        with self.assertRaises(V.TechnicalFinalError):
            V.verify(ROOT, "reports/assistant-results/latest.json")
        with patch.object(V, "projection", return_value={}):
            with self.assertRaises(V.TechnicalFinalError):
                V.verify(ROOT)

    def test_public_comment_does_not_claim_science(self):
        report, _ = V.verify(ROOT)
        body = S.technical_closure_body(report, "a" * 40)
        self.assertIn(V.STATUS, body)
        self.assertIn("Scientific execution: NOT EXECUTED", body)
        self.assertNotIn(S.header("V85", S.CLOSE_STATUS), body)
        with self.assertRaises(Exception):
            S.matching_comment([{"body": S.header("V85", S.CLOSE_STATUS),
                                 "id": "test", "url": "test"}], "V85", body)

    def test_technical_receipt_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(D, "RECEIPT_DIR", Path(tmp)):
                path = D.write_receipt({"step": "V85", "command": "FINAL-DEV-FLOW",
                                        "action": "close"}, "a" * 64, "b" * 40, "test")
                data = json.loads(path.read_text())
                self.assertEqual(data["closure_scope"], "TECHNICAL_ONLY")
                self.assertIs(data["scientific_execution_completed"], False)


if __name__ == "__main__":
    unittest.main()
