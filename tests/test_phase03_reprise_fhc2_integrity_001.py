"""CPU-only structural tests for the read-only FHC2 GOGIT recovery audit."""
from __future__ import annotations

import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "tools/public-audits/phase03_reprise_fhc2_integrity_001.py"
GOGIT = ROOT / "tools/gogit_public.py"


def assigned_node(tree: ast.AST, name: str) -> ast.AST:
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == name for target in node.targets
        ):
            return node.value
    raise AssertionError(f"Missing reviewed assignment: {name}")


class FHC2RecoveryAuditTests(unittest.TestCase):
    def test_01_numeric_schema_allowlisted(self) -> None:
        audit = ast.parse(AUDIT.read_text(encoding="utf-8"))
        wrapper = ast.parse(GOGIT.read_text(encoding="utf-8"))
        fields = assigned_node(audit, "metrics")
        self.assertIsInstance(fields, ast.Dict)
        names = {ast.literal_eval(k) for k in fields.keys}
        allowlist = ast.literal_eval(assigned_node(wrapper, "METRIC_KEYS"))
        self.assertEqual(len(names), 22)
        self.assertTrue(names <= allowlist)
        self.assertEqual(len(names), len(fields.keys))

    def test_02_hash_stability_is_not_historical_attestation(self) -> None:
        audit = AUDIT.read_text(encoding="utf-8")
        self.assertIn("if before != after:", audit)
        self.assertIn('"REPRISE_SHA256_PINNED": 0', audit)
        self.assertIn('"REPRISE_HASHES_STABLE": 1', audit)
        self.assertIn("checkpoint-cycle-02.pt", audit)
        self.assertIn("checkpoint-last.pt", audit)
        self.assertIn("checkpoint-best.pt", audit)

    def test_03_frozen_scientific_boundaries(self) -> None:
        audit = AUDIT.read_text(encoding="utf-8")
        for forbidden in ("optimizer.step(", "scheduler.step(", "torch.save(", "load_blind(", "build_blind("):
            self.assertNotIn(forbidden, audit)
        self.assertIn('"TRAINING_AUTHORIZED": 0', audit)
        self.assertIn('"TRAINING_STARTED": 0', audit)
        self.assertIn('"REPRISE_BLIND_ACCESS": 0', audit)
        self.assertIn("V84-start.json", audit)
        self.assertIn("V83_REFIT_PRED_CHANGED", audit)

    def test_04_gogit_source_and_result_marker(self) -> None:
        wrapper = GOGIT.read_text(encoding="utf-8")
        audit = AUDIT.read_text(encoding="utf-8")
        self.assertIn("SOURCE_PHASE03_REPRISE_FHC2", wrapper)
        self.assertIn('tracked == "tools/public-audits/phase03_reprise_fhc2_integrity_001.py"', wrapper)
        self.assertIn("##### SECTION RESULTS FOR ASSISTANT ######", audit)
        self.assertIn("torch.cuda.is_bf16_supported()", audit)


if __name__ == "__main__":
    unittest.main()
