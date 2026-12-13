"""Synthetic Git-committed V84 approval-pair contract tests, CPU-only.

No production approval files are created, no model is loaded, and no
scientific execution is authorized. All test files are temporary.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import v84_permit_transition_contract as C  # noqa: E402


def git(root: Path, *args: str) -> str:
    cmd = ["git", "-C", str(root), *args]
    return subprocess.run(
        cmd, text=True, capture_output=True, check=True, timeout=30,
    ).stdout.strip()


class V84RuntimeApprovalTests(unittest.TestCase):
    def test_01_controller_requires_reviewed_pair_before_checkpoint_access(self):
        source = (ROOT / C.SOURCE_PATH).read_text(encoding="utf-8")
        module = ast.parse(source)
        gate = next(
            x for x in module.body
            if isinstance(x, ast.FunctionDef) and x.name == "verify_execution_gate"
        )
        self.assertIn('from v84_permit_transition_contract import inspect', source)
        self.assertIn('inspect_approval(ROOT) != "APPROVED_REVIEWED"', source)
        permit_validation = source.index("if permit != expected:")
        review_gate = source.index('inspect_approval(ROOT) != "APPROVED_REVIEWED"')
        dependency_gate = source.index("if blob(PROTOCOL) != PROTOCOL_BLOB:")
        self.assertLess(permit_validation, review_gate)
        self.assertLess(review_gate, dependency_gate)
        compute = next(
            x for x in module.body
            if isinstance(x, ast.FunctionDef) and x.name == "compute"
        )
        first = compute.body[0]
        self.assertIsInstance(first, ast.Expr)
        self.assertIsInstance(first.value, ast.Call)
        self.assertIsInstance(first.value.func, ast.Name)
        self.assertEqual(first.value.func.id, "verify_execution_gate")
        self.assertIn('SOURCE_SHA = "' + C.SOURCE_SHA + '"',
                      (ROOT / "tools/v84_permit_transition_contract.py")
                      .read_text(encoding="utf-8"))

    def test_02_synthetic_committed_pair_accepted_only_by_static_contract(self):
        with tempfile.TemporaryDirectory(prefix="v84-approval-fixture-") as tmp:
            root = Path(tmp)
            git(root, "init", "-q")
            for rel in (C.PROTOCOL_PATH, C.SOURCE_PATH):
                dst = root / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / rel, dst)
            permit = root / C.PERMIT_PATH
            permit.parent.mkdir(parents=True, exist_ok=True)
            permit.write_text(json.dumps({
                "schema_version": 1,
                "command": C.COMMAND,
                "step": "V84",
                "status": "APPROVED",
                "scope": C.SCOPE,
                "protocol_blob": C.PROTOCOL_SHA,
                "source_blob": C.SOURCE_SHA,
            }, sort_keys=True) + "\n", encoding="utf-8")
            permit_sha = git(root, "hash-object", "--", str(permit))
            approval = root / C.APPROVAL_PATH
            approval.parent.mkdir(parents=True, exist_ok=True)
            approval.write_text(json.dumps({
                "schema_version": 1,
                "step": "V84",
                "status": "APPROVED",
                "authorization_command": C.COMMAND,
                "scope": C.SCOPE,
                "explicit_operator_authorization": True,
                "training_authorized": False,
                "blind_access_authorized": False,
                "checkpoint_write_authorized": False,
                "protocol_blob": C.PROTOCOL_SHA,
                "source_blob": C.SOURCE_SHA,
                "permit_blob": permit_sha,
            }, sort_keys=True) + "\n", encoding="utf-8")
            git(root, "add", "--", ".")
            git(root, "-c", "user.name=V84 Fixture",
                "-c", "user.email=v84-fixture@invalid.example",
                "commit", "-qm", "Synthetic V84 permit pair")
            self.assertEqual(C.inspect(root), "APPROVED_REVIEWED")

            # A changed or missing approval must fail, even with a valid
            # committed permit. No files in the actual checkout are touched.
            approval.write_text('{"status":"APPROVED"}\n', encoding="utf-8")
            with self.assertRaises((ValueError, subprocess.CalledProcessError)):
                C.inspect(root)
            git(root, "checkout", "--", C.APPROVAL_PATH)
            self.assertEqual(C.inspect(root), "APPROVED_REVIEWED")
            approval.unlink()
            with self.assertRaises(ValueError):
                C.inspect(root)
            git(root, "checkout", "--", C.APPROVAL_PATH)
            permit.unlink()
            with self.assertRaises(ValueError):
                C.inspect(root)

    def test_03_repository_remains_nonapproved(self):
        permit = ROOT / C.PERMIT_PATH
        approval = ROOT / C.APPROVAL_PATH
        self.assertFalse(permit.exists() or permit.is_symlink())
        self.assertFalse(approval.exists() or approval.is_symlink())
        self.assertEqual(C.inspect(ROOT), "ABSENT")


if __name__ == "__main__":
    unittest.main()
