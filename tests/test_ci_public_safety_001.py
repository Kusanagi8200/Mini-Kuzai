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


if __name__ == "__main__":
    unittest.main()
