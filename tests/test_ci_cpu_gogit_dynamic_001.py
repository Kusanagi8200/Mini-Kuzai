"""CPU-only regression tests for a future-run GitHub Actions -> GOGIT import."""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "tools/public-audits/phase03_ci_cpu_matrix_dynamic_001.py"
GOGIT = ROOT / "tools/gogit_public.py"

spec = importlib.util.spec_from_file_location("dynamic_gogit_test", AUDIT)
if spec is None or spec.loader is None:
    raise RuntimeError("Dynamic importer unavailable")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


def assigned_literal(src: str, name: str):
    tree = ast.parse(src)
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise AssertionError(f"Missing pinned constant {name}")


class DynamicGogitTests(unittest.TestCase):
    def setUp(self):
        self.run_id = 49104066006
        self.sha = "a" * 40
        self.merge_sha = "b" * 40
        self.run = {
            "id": self.run_id,
            "event": "pull_request",
            "status": "completed",
            "conclusion": "success",
            "head_sha": self.sha,
            "path": M.WORKFLOW + "@refs/pull/18/merge",
            "head_repository": {"full_name": M.REPO},
        }
        names = [f"CPU / {lane}" for lane in M.LANES] + ["Aggregate verified CPU evidence"]
        self.jobs = {
            "total_count": 4,
            "jobs": [
                {"name": name, "status": "completed", "conclusion": "success", "run_id": self.run_id}
                for name in names
            ],
        }
        self.artifacts = {
            "artifacts": [
                {"name": name, "expired": False, "size_in_bytes": 300,
                 "workflow_run": {"id": self.run_id}}
                for name in M.ARTIFACTS.values()
            ]
        }
        self.expected = {
            "CI_CPU_MATRIX_PASS": 1,
            "CI_CPU_LANES": 3,
            "CI_CPU_TESTS_RUN": 15,
            "CI_CPU_TESTS_FAILED": 0,
            "CI_CPU_TESTS_ERRORS": 0,
            "CI_CPU_TESTS_SKIPPED": 0,
            "CI_CPU_TRAINING_STARTED": 0,
            "CI_CPU_TRAINING_AUTHORIZED": 0,
            "CI_CPU_BLIND_ACCESS": 0,
            "CI_CPU_CHECKPOINT_ACCESS": 0,
            "CI_CPU_V84_STARTED": 0,
        }
        self.documents = {}
        for lane in M.LANES:
            self.documents[lane] = {
                "schema_version": 1, "lane": lane, "commit": self.merge_sha,
                "pass": 1, "tests_run": 5, "failures": 0, "errors": 0,
                "skipped": 0, "training_started": 0, "training_authorized": 0,
                "blind_access": 0, "checkpoint_access": 0,
            }
        self.documents["aggregate"] = {
            "schema_version": 1,
            "type": "PUBLIC_CPU_TESTS_ONLY",
            "commit": self.merge_sha, "metrics": self.expected,
            "gogit_published": False,
        }

    def fake_api(self, run_id, suffix):
        self.assertEqual(run_id, self.run_id)
        return {"": self.run, "/jobs?per_page=100": self.jobs,
                "/artifacts?per_page=100": self.artifacts}[suffix]

    def fake_gh(self, *args):
        self.assertEqual(args[:2], ("run", "download"))
        name = args[args.index("-n") + 1]
        dest = Path(args[args.index("-D") + 1])
        lane = next(k for k, v in M.ARTIFACTS.items() if v == name)
        (dest / (lane + ".json")).write_text(json.dumps(self.documents[lane]), encoding="utf-8")
        return ""

    def execute(self):
        with patch.object(M, "api", side_effect=self.fake_api), patch.object(M, "gh", side_effect=self.fake_gh):
            return M.audit(self.run_id)

    def test_01_explicit_run_id_required(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(RuntimeError):
                M.required_run_id()
        with patch.dict(os.environ, {"MINI_KUZAI_CI_RUN_ID": str(self.run_id)}):
            self.assertEqual(M.required_run_id(), self.run_id)
        with patch.dict(os.environ, {"MINI_KUZAI_CI_RUN_ID": "-1"}):
            with self.assertRaises(RuntimeError):
                M.required_run_id()

    def test_02_public_matrix_accepted_and_run_identified(self):
        m = self.execute()
        self.assertEqual(m["CI_CPU_MATRIX_PASS"], 1)
        self.assertEqual(m["CI_CPU_TESTS_RUN"], 15)
        self.assertEqual(m["CI_CPU_RUN_ID"], self.run_id)
        self.assertEqual(m["TRAINING_AUTHORIZED"], 0)
        self.assertEqual(m["CI_CPU_BLIND_ACCESS"], 0)

    def test_03_wrong_repository_or_event_rejected(self):
        self.run["head_repository"]["full_name"] = "other/repository"
        with self.assertRaises(RuntimeError):
            self.execute()
        self.run["head_repository"]["full_name"] = M.REPO
        self.run["event"] = "push"
        with self.assertRaises(RuntimeError):
            self.execute()

    def test_04_mixed_revision_and_failed_lane_rejected(self):
        self.documents["safety"]["commit"] = "c" * 40
        with self.assertRaises(RuntimeError):
            self.execute()
        self.documents["safety"]["commit"] = self.merge_sha
        self.documents["evidence"]["failures"] = 1
        with self.assertRaises(RuntimeError):
            self.execute()

    def test_05_duplicate_or_missing_artifact_rejected(self):
        self.artifacts["artifacts"][0]["name"] = M.ARTIFACTS["safety"]
        with self.assertRaises(RuntimeError):
            self.execute()

    def test_06_manual_checkout_requires_source_sha(self):
        self.run["event"] = "workflow_dispatch"
        self.run["head_branch"] = "main"
        with self.assertRaises(RuntimeError):
            self.execute()
        self.documents["aggregate"]["commit"] = self.sha
        for lane in M.LANES:
            self.documents[lane]["commit"] = self.sha
        self.assertEqual(self.execute()["CI_CPU_RUN_ID"], self.run_id)

    def test_07_static_gogit_contract_and_read_only_scope(self):
        wrapper = GOGIT.read_text(encoding="utf-8")
        audit = AUDIT.read_text(encoding="utf-8")
        self.assertIn("CI_CPU_RUN_ID", assigned_literal(wrapper, "METRIC_KEYS"))
        self.assertGreaterEqual(
            assigned_literal(wrapper, "METRIC_MAX_OVERRIDES")["CI_CPU_RUN_ID"],
            self.run_id,
        )
        self.assertIn('tracked == "tools/public-audits/phase03_ci_cpu_matrix_dynamic_001.py"', wrapper)
        self.assertIn("SOURCE_PHASE03_CI_CPU_DYNAMIC", wrapper)
        for forbidden in (
            "torch.load(", "torch.save(", "optimizer.step(", "git push",
            "git commit", "git add", "load_blind(", "build_blind(",
        ):
            self.assertNotIn(forbidden, audit)


if __name__ == "__main__":
    unittest.main()
