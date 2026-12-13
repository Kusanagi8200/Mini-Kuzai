"""V84 approved preflight integration tests: stdlib only, never run science."""
from __future__ import annotations

import ast
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/v84_approved_readonly_preflight.py"
HISTORICAL = ROOT / "tools/public-audits/phase03_v84_cpu_readiness_001.py"


def load():
    spec = importlib.util.spec_from_file_location("v84_preflight_synthetic_tests", SCRIPT)
    if spec is None or spec.loader is None:
        raise AssertionError("Preflight module cannot be loaded")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class V84ApprovedPreflightTests(unittest.TestCase):
    def test_01_inert_import_and_exact_source_pins(self):
        p = load()
        self.assertEqual(p.ROOT, ROOT)
        self.assertTrue(HISTORICAL.is_file())
        required = {
            "tools/v84_matched_flip_set_control.py":
                "caffaad634076f2a9868fe388f745969e0099a1c",
            "tools/v84_permit_transition_contract.py":
                "d5cfb4a97b9bb031e2e1e441ff0a02b339f5acfd",
            "tools/public-audits/phase03_v84_scientific_aggregate_001.py":
                "661b891869c9d66ff75d4651c75ed80461e2817c",
            "tools/v84_matched_flip_aggregate.py":
                "cc0cdcf08cc83155fc0367bc0847c95bed923cee",
        }
        for file, pin in required.items():
            with self.subTest(file=file):
                self.assertEqual(p.PINS[file], pin)

    def test_02_no_model_training_or_science_at_import(self):
        source = SCRIPT.read_text(encoding="utf-8")
        ast.parse(source)
        for forbidden in (
            "import torch", "from torch", "torch.load(",
            "optimizer.step(", "scheduler.step(", ".backward(",
            "torch.save(", "model.load_state_dict(", "git push",
            "git commit", "BLIND /", "build_blind(",
        ):
            self.assertNotIn(forbidden, source)
        self.assertIn("from v84_permit_transition_contract import inspect", source)
        self.assertIn('if inspect(ROOT) != "APPROVED_REVIEWED":', source)
        self.assertIn("legacy.verify_reports()", source)
        self.assertIn('if git("status", "--porcelain"):', source)
        self.assertIn("if second != first:", source)
        self.assertIn('("V84_SCIENTIFIC_EXECUTION_STARTED", 0)', source)

    def test_03_local_sha_rejects_missing_empty_and_symlink(self):
        p = load()
        with tempfile.TemporaryDirectory(prefix="v84-preflight-synthetic-") as tmp:
            root = Path(tmp)
            valid = root / "valid.bin"
            empty = root / "empty.bin"
            link = root / "symlink.bin"
            valid.write_bytes(b"synthetic-only\n")
            empty.write_bytes(b"")
            link.symlink_to(valid)
            self.assertEqual(len(p.local_sha256(valid)), 64)
            for path in (empty, link, root / "missing"):
                with self.subTest(path=path.name):
                    with self.assertRaises(RuntimeError):
                        p.local_sha256(path)

    def test_04_historic_preflight_preserved_and_no_execution_in_ci(self):
        source = SCRIPT.read_text(encoding="utf-8")
        legacy = HISTORICAL.read_text(encoding="utf-8")
        self.assertIn('"5a76022f66c14d33a04105511a177af30390081d"', legacy)
        self.assertIn('if rel == "tools/v84_matched_flip_set_control.py":', source)
        self.assertIn("continue", source)
        self.assertIn("if __name__ == \"__main__\":", source)
        self.assertNotIn("legacy.main()", source)


if __name__ == "__main__":
    unittest.main()
