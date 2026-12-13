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
        import sys
        sys.path.insert(0, str(ROOT / "tools"))
        from v84_permit_transition_contract import inspect
        self.assertIn(inspect(ROOT), {"ABSENT", "APPROVED_REVIEWED"})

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
        sys.path.insert(0, str(ROOT / "tools"))
        from v84_permit_transition_contract import inspect
        state = inspect(ROOT)
        if state == "APPROVED_REVIEWED":
            # Do not run --execute in any GitHub CI job after approval.
            source = (ROOT / "tools/v84_matched_flip_set_control.py").read_text(encoding="utf-8")
            self.assertIn('verify_execution_gate()', source)
            self.assertIn('if not args.execute:', source)
            return
        self.assertEqual(state, "ABSENT")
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

    def test_11_v84_readiness_is_stdlib_only_and_no_model_access(self):
        import ast
        path = ROOT / "tools/public-audits/phase03_v84_cpu_readiness_001.py"
        self.assertTrue(path.is_file())
        self.assertFalse(path.is_symlink())
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                self.assertNotIn("torch", [alias.name for alias in node.names])
            if isinstance(node, ast.ImportFrom):
                self.assertNotEqual(node.module, "torch")
        for forbidden in (
            "torch.load(", "torch.save(", "optimizer.step(",
            "scheduler.step(", ".backward(", "build_blind(",
            "load_blind(", "nvidia-smi", "git push", "git commit",
            "weights_only=False", "subprocess.Popen(",
        ):
            self.assertNotIn(forbidden, source)
        self.assertIn('BEFORE =', source.replace("before =", "BEFORE ="))
        self.assertIn("if before != after:", source)
        self.assertIn("V84_PREFLIGHT_HISTORIC_SHA_PIN", source)
        self.assertIn('"automation/science/authorizations/V84-execute.json"', source)

    def test_12_v84_readiness_registered_in_gogit_schema(self):
        import ast
        audit = ROOT / "tools/public-audits/phase03_v84_cpu_readiness_001.py"
        gogit = (ROOT / "tools/gogit_public.py").read_text(encoding="utf-8")
        ast.parse(audit.read_text(encoding="utf-8"))
        tree = ast.parse(gogit)
        keys = None
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == "METRIC_KEYS"
                for target in node.targets
            ):
                keys = ast.literal_eval(node.value)
        self.assertIsInstance(keys, set)
        required = {
            "SEMANTIC_VALIDATION_COMPLETE",
            "TRAINING_AUTHORIZED",
            "TRAINING_STARTED",
            "V84_PREFLIGHT_PASS",
            "V84_PREFLIGHT_CPU_ONLY",
            "V84_PREFLIGHT_START_RECEIPT",
            "V84_PREFLIGHT_SOURCES_PIN",
            "V84_PREFLIGHT_CHECKPOINTS",
            "V84_PREFLIGHT_CHECKPOINT_HASHES",
            "V84_PREFLIGHT_HASH_STABLE",
            "V84_PREFLIGHT_HISTORIC_SHA_PIN",
            "V84_PREFLIGHT_EXEC_PERMIT",
            "V84_PREFLIGHT_BLIND_ACCESS",
            "V84_PREFLIGHT_SCIENTIFIC_EXECUTION",
        }
        self.assertTrue(required <= keys)
        self.assertIn('return SOURCE_PHASE03_V84_PREFLIGHT', gogit)
        self.assertIn(
            'if tracked == "tools/public-audits/phase03_v84_cpu_readiness_001.py":',
            gogit,
        )

    def test_13_v84_preserves_prior_readiness_provenance_and_current_pins(self):
        import subprocess
        historical = (
            ROOT / "tools/public-audits/phase03_v84_cpu_readiness_001.py"
        ).read_text(encoding="utf-8")
        # The already-published preflight is historical evidence. Do not
        # rewrite its prior controller pin when hardening the runtime gate.
        self.assertIn(
            '"5a76022f66c14d33a04105511a177af30390081d"',
            historical,
        )
        current = {
            "tools/v84_matched_flip_set_control.py":
                "caffaad634076f2a9868fe388f745969e0099a1c",
            "tools/v84_matched_flip_aggregate.py":
                "cc0cdcf08cc83155fc0367bc0847c95bed923cee",
            "phases/MINI-KUZAI-PHASE-03-V84-FROZEN-MATCHED-FLIP-SET-PROTOCOL-002.md":
                "52c6508be57bdc1f940cea04b8494681686705ea",
        }
        for name, expected in current.items():
            with self.subTest(name=name):
                actual = subprocess.run(
                    ["git", "hash-object", "--", str(ROOT / name)],
                    capture_output=True, text=True, check=True,
                ).stdout.strip()
                self.assertEqual(actual, expected)
        contract = (
            ROOT / "tools/v84_permit_transition_contract.py"
        ).read_text(encoding="utf-8")
        self.assertIn(
            'SOURCE_SHA = "caffaad634076f2a9868fe388f745969e0099a1c"',
            contract,
        )

    def test_14_v84_authorization_review_is_explicitly_not_approved(self):
        import json
        state_path = ROOT / "reviews/v84-readonly-execution-authorization/REVIEW-001.json"
        text_path = ROOT / "reviews/v84-readonly-execution-authorization/REVIEW-001.md"
        self.assertTrue(state_path.is_file())
        self.assertTrue(text_path.is_file())
        self.assertFalse(state_path.is_symlink())
        self.assertFalse(text_path.is_symlink())
        state = json.loads(state_path.read_text(encoding="utf-8"))
        self.assertEqual(state["schema_version"], 1)
        self.assertEqual(state["step"], "V84")
        self.assertEqual(state["status"], "REVIEW_PENDING_NOT_APPROVED")
        for field in (
            "authorization_granted", "scientific_execution_permitted",
            "scientific_execution_started", "training_authorized",
            "checkpoint_write_authorized", "blind_access_authorized",
            "semantic_validation_complete", "actual_permit_present",
        ):
            self.assertIs(state[field], False)
        self.assertIs(state["future_approval_required"], True)
        self.assertEqual(
            state["proposed_permit_path"],
            "automation/science/authorizations/V84-execute.json",
        )
        permit = ROOT / state["proposed_permit_path"]
        self.assertFalse(permit.is_symlink())
        # REVIEW-001 is immutable historical nonapproval. Future permission
        # must have a distinct committed APPROVAL-001, never rewrite REVIEW-001.
        import sys
        sys.path.insert(0, str(ROOT / "tools"))
        from v84_permit_transition_contract import inspect
        self.assertIn(inspect(ROOT), {"ABSENT", "APPROVED_REVIEWED"})
        self.assertEqual(
            state["protocol_blob"],
            "52c6508be57bdc1f940cea04b8494681686705ea",
        )
        self.assertEqual(
            state["scientific_source_blob"],
            "5a76022f66c14d33a04105511a177af30390081d",
        )

    def test_15_v84_review_preserves_sign_top1_validity_warning(self):
        review = (
            ROOT / "reviews/v84-readonly-execution-authorization/REVIEW-001.md"
        ).read_text(encoding="utf-8")
        scorer = (
            ROOT / "tools/v82_post_continuation_context_order_replication.py"
        ).read_text(encoding="utf-8")
        self.assertIn("rank-one diagnostic vector", review)
        self.assertIn("two independent confirmations", review)
        self.assertIn("torch.sign", review.lower().replace("sign changes", "torch.sign"))
        self.assertIn("residual_t.unsqueeze(0)", scorer)
        self.assertIn("alpha_original.unsqueeze(1)", scorer)
        self.assertIn("NO SCIENTIFIC EXECUTION", review)

    def test_16_v84_review_lists_transition_gates_without_granting_them(self):
        import json
        state = json.loads((
            ROOT / "reviews/v84-readonly-execution-authorization/REVIEW-001.json"
        ).read_text(encoding="utf-8"))
        gates = set(state["open_review_gates"])
        self.assertEqual(len(gates), 6)
        for required in (
            "SCIENTIFIC_DIAGNOSTIC_SIGN_TOP1_DEPENDENCE",
            "GOGIT_V84_NUMERIC_ALLOWLIST_AND_PRODUCER",
            "CI_PERMIT_TRANSITION_WITHOUT_REMOVING_FAIL_CLOSED_GUARDS",
            "FHC2_CHECKPOINT_SHA256_BEFORE_AFTER_AND_REPLAY",
            "SPLIT_AND_PRIVATE_DATA_BOUNDARY",
            "EXPLICIT_OPERATOR_APPROVAL",
        ):
            self.assertIn(required, gates)
        review = (
            ROOT / "reviews/v84-readonly-execution-authorization/REVIEW-001.md"
        ).read_text(encoding="utf-8")
        for required in ("NOT APPROVED", "No execution permit created", "GOGIT", "BLIND"):
            self.assertIn(required.lower(), review.lower())

    def test_17_v84_transition_rejects_partial_or_symlinked_permits(self):
        import sys
        import tempfile
        sys.path.insert(0, str(ROOT / "tools"))
        from v84_permit_transition_contract import (
            PERMIT_PATH, APPROVAL_PATH, inspect,
        )
        with tempfile.TemporaryDirectory(prefix="v84-permit-contract-") as folder:
            root = Path(folder)
            self.assertEqual(inspect(root), "ABSENT")
            permit = root / PERMIT_PATH
            permit.parent.mkdir(parents=True)
            permit.write_text('{"status":"APPROVED"}', encoding="utf-8")
            with self.assertRaises(ValueError):
                inspect(root)
            permit.unlink()
            permit.symlink_to("/dev/null")
            with self.assertRaises(ValueError):
                inspect(root)
            permit.unlink()
            approval = root / APPROVAL_PATH
            approval.parent.mkdir(parents=True)
            approval.write_text('{"status":"APPROVED"}', encoding="utf-8")
            with self.assertRaises(ValueError):
                inspect(root)

    def test_18_v84_transition_requires_review_and_immutable_pins(self):
        contract = (
            ROOT / "tools/v84_permit_transition_contract.py"
        ).read_text(encoding="utf-8")
        for required in (
            "APPROVAL-001.json",
            "explicit_operator_authorization",
            "checkpoint_write_authorized",
            "training_authorized",
            "blind_access_authorized",
            "committed_blob(root, PERMIT_PATH)",
            "committed_blob(root, APPROVAL_PATH)",
            "APPROVED_REVIEWED",
            "PROTOCOL_SHA",
            "SOURCE_SHA",
        ):
            self.assertIn(required, contract)
        self.assertNotIn("torch.load(", contract)
        self.assertNotIn("git push", contract)


if __name__ == "__main__":
    unittest.main()
