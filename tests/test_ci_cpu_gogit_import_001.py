"""Static, CPU-only tests of GitHub Actions -> GOGIT public provenance importer."""
from __future__ import annotations

import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "tools/public-audits/phase03_ci_cpu_matrix_evidence_001.py"
WRAPPER = ROOT / "tools/gogit_public.py"


def assigned_literal(source: str, name: str):
    tree = ast.parse(source)
    for node in tree.body:
        if isinstance(node, ast.Assign):
            if any(isinstance(target, ast.Name) and target.id == name for target in node.targets):
                return ast.literal_eval(node.value)
    raise AssertionError(f"Missing public constant: {name}")


class ActionsGogitImportTests(unittest.TestCase):
    def test_01_pinned_workflow_run_and_pull_request_head(self):
        src = AUDIT.read_text(encoding="utf-8")
        self.assertEqual(assigned_literal(src, "RUN_ID"), 49104066006)
        self.assertEqual(
            assigned_literal(src, "EXPECTED_HEAD"),
            "6a55af2e7cf9acaf753411cb16938abf123f91cc",
        )
        self.assertEqual(
            assigned_literal(src, "WORKFLOW"),
            ".github/workflows/ci-public-cpu-matrix.yml",
        )
        self.assertEqual(set(assigned_literal(src, "LANES")), {"schema", "evidence", "safety"})

    def test_02_gogit_allowlist_and_provenance_label(self):
        wrapper = WRAPPER.read_text(encoding="utf-8")
        src = AUDIT.read_text(encoding="utf-8")
        allowed = assigned_literal(wrapper, "METRIC_KEYS")
        names = {
            "CI_CPU_MATRIX_PASS", "CI_CPU_LANES", "CI_CPU_TESTS_RUN", "CI_CPU_TESTS_FAILED",
            "CI_CPU_TESTS_ERRORS", "CI_CPU_TESTS_SKIPPED", "CI_CPU_TRAINING_STARTED",
            "CI_CPU_TRAINING_AUTHORIZED", "CI_CPU_BLIND_ACCESS", "CI_CPU_CHECKPOINT_ACCESS",
            "CI_CPU_V84_STARTED", "CI_CPU_ARTIFACTS_VERIFIED", "CI_CPU_JOBS_VERIFIED",
            "CI_CPU_PROVENANCE_PASS", "CI_CPU_HEAD_PINNED", "CI_CPU_REVISION_CONSISTENT",
        }
        self.assertTrue(names <= allowed)
        self.assertIn('tracked == "tools/public-audits/phase03_ci_cpu_matrix_evidence_001.py"', wrapper)
        self.assertIn("SOURCE_PHASE03_CI_CPU_MATRIX", wrapper)
        self.assertIn("##### SECTION RESULTS FOR ASSISTANT ######", src)

    def test_03_no_mutation_or_sensitive_files(self):
        src = AUDIT.read_text(encoding="utf-8")
        for forbidden in (
            "torch.load(", "torch.save(", "optimizer.step(", "scheduler.step(",
            "load_blind(", "build_blind(", "git push", "git commit", "git add",
            "gh auth token", "GH_TOKEN", "GITHUB_TOKEN", "checkpoint-last.pt",
        ):
            self.assertNotIn(forbidden, src)
        self.assertIn("TemporaryDirectory(", src)
        self.assertIn('"TRAINING_AUTHORIZED": 0', src)
        self.assertIn('"TRAINING_STARTED": 0', src)

    def test_04_revision_and_job_provenance_gates(self):
        src = AUDIT.read_text(encoding="utf-8")
        self.assertIn("head_sha", src)
        self.assertIn("head_repository", src)
        self.assertIn("workflow_run", src)
        self.assertIn("run.get(\"conclusion\") == \"success\"", src)
        self.assertIn("item.get(\"commit\") == revision", src)
        self.assertIn('summary.get("gogit_published") is False', src)
        self.assertIn('item.get("checkpoint_access") == 0', src)


if __name__ == "__main__":
    unittest.main()
