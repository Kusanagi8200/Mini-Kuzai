"""CPU-only static safety checks for the GitHub-hosted public matrix."""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/ci-public-cpu-matrix.yml"
RUNNER = ROOT / "tools/ci_public_cpu_matrix.py"


class PublicCPUSafetyTests(unittest.TestCase):
    def test_01_read_only_github_permissions(self):
        yml = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("permissions:\n  contents: read", yml)
        self.assertIn("persist-credentials: false", yml)
        self.assertNotIn("pull_request_target", yml)
        self.assertNotIn("contents: write", yml)

    def test_02_hosted_cpu_and_parallel_matrix(self):
        yml = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("runs-on: ubuntu-24.04", yml)
        self.assertIn("lane: [schema, evidence, safety]", yml)
        self.assertIn("fail-fast: false", yml)
        self.assertNotIn("self-hosted", yml)

    def test_03_no_sensitive_inputs_or_automatic_publication(self):
        yml = WORKFLOW.read_text(encoding="utf-8")
        for forbidden in (
            "secrets.", "ssh ", "scp ", "git push", "nvidia-smi",
            "/root/Mini-Kuzai/", "workflow_call:", "schedule:",
            "repository_dispatch:", "pull_request_target:",
        ):
            self.assertNotIn(forbidden, yml)

    def test_04_runner_has_no_training_or_checkpoint_io(self):
        script = RUNNER.read_text(encoding="utf-8")
        for forbidden in (
            "import torch", "torch.load(", "torch.save(", "optimizer.step(",
            "scheduler.step(", "checkpoint-last.pt", "load_blind(",
            "build_blind(", "git push", "git commit",
        ):
            self.assertNotIn(forbidden, script)

    def test_05_reports_distinguish_artifact_from_gogit_publication(self):
        script = RUNNER.read_text(encoding="utf-8")
        self.assertIn('"gogit_published": False', script)
        self.assertIn('"training_authorized": 0', script)
        self.assertIn('"checkpoint_access": 0', script)
        self.assertIn('MARKER = "##### SECTION RESULTS FOR ASSISTANT ######"', script)

    def test_06_v84_cpu_synthetic_suite_is_registered(self):
        runner = RUNNER.read_text(encoding="utf-8")
        self.assertIn("test_v84_matched_flip_aggregate_001.py", runner)
        self.assertIn("suite = unittest.TestSuite()", runner)
        synthetic = ROOT / "tests/test_v84_matched_flip_aggregate_001.py"
        self.assertTrue(synthetic.is_file())
        self.assertFalse(synthetic.is_symlink())

    def test_07_v84_scientific_entrypoint_is_inert_without_separate_permit(self):
        import ast
        path = ROOT / "tools/v84_matched_flip_set_control.py"
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        top_imports = [
            node for node in tree.body
            if isinstance(node, (ast.Import, ast.ImportFrom))
        ]
        for node in top_imports:
            if isinstance(node, ast.Import):
                self.assertNotIn("torch", [alias.name for alias in node.names])
            else:
                self.assertNotEqual(node.module, "torch")
        methods = {
            node.name: node for node in tree.body
            if isinstance(node, ast.FunctionDef)
        }
        self.assertIn("verify_execution_gate", methods)
        self.assertIn("compute", methods)
        self.assertIn("main", methods)
        first = methods["compute"].body[0]
        self.assertIsInstance(first, ast.Expr)
        self.assertIsInstance(first.value, ast.Call)
        self.assertIsInstance(first.value.func, ast.Name)
        self.assertEqual(first.value.func.id, "verify_execution_gate")
        self.assertIn('PERMIT = ROOT / "automation/science/authorizations/V84-execute.json"', source)
        self.assertIn('"AUTHORIZE-V84-READONLY-EXECUTION"', source)
        self.assertIn('parser.add_argument("--execute", action="store_true")', source)
        self.assertIn("if not args.execute:", source)
        permit = ROOT / "automation/science/authorizations/V84-execute.json"
        self.assertFalse(permit.exists() or permit.is_symlink())

    def test_08_v84_scientific_source_has_no_optimizer_or_checkpoint_write(self):
        source = (
            ROOT / "tools/v84_matched_flip_set_control.py"
        ).read_text(encoding="utf-8")
        for forbidden in (
            "torch.save(", "optimizer.step(", "scheduler.step(",
            ".backward(", "load_blind(", "build_blind(",
            "torch.optim", "git push", "git commit",
            "subprocess.Popen(", "torch.set_grad_enabled(True)",
        ):
            self.assertNotIn(forbidden, source)
        self.assertIn("torch.set_grad_enabled(False)", source)
        self.assertIn("torch.inference_mode()", source)
        self.assertIn("if first != second or fingerprints() != before:", source)

    def test_09_v84_no_execution_without_committed_permit(self):
        import subprocess
        import sys
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "tools/v84_matched_flip_set_control.py"),
                "--execute",
            ],
            cwd=ROOT, text=True, capture_output=True,
            check=False, timeout=10,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("no approved permit", proc.stderr)
        self.assertNotIn("##### SECTION RESULTS FOR ASSISTANT ######", proc.stdout)

    def test_10_v84_static_dependency_pins_match_frozen_report(self):
        import ast
        source = (
            ROOT / "tools/v84_matched_flip_set_control.py"
        ).read_text(encoding="utf-8")
        tree = ast.parse(source)
        self.assertTrue(tree.body)
        self.assertIn(
            'PROTOCOL_BLOB = "52c6508be57bdc1f940cea04b8494681686705ea"',
            source,
        )
        self.assertIn('"0ee59a66f20aef72536495e47f4d1176ce5ec4a8"', source)
        self.assertIn('"2094af213be902b537e244e83d63c999712a636b"', source)
        self.assertIn('"697f9761a60be07f21999457be9e0b74455304e8"', source)


if __name__ == "__main__":
    unittest.main()
