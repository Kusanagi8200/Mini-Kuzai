"""V84 formal execution request review: public CPU-only evidence checks.

This suite validates a non-authorizing request. It never runs Torch,
loads checkpoints, creates permits, accesses BLIND or publishes reports.
"""
from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUEST = ROOT / "reviews/v84-readonly-execution-authorization/EXECUTION-REQUEST-001.json"
DOCUMENT = ROOT / "reviews/v84-readonly-execution-authorization/EXECUTION-REQUEST-001.md"


def committed_blob(path: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(ROOT), "hash-object", "--", str(ROOT / path)],
        check=True, capture_output=True, text=True, timeout=30,
    )
    return result.stdout.strip()


class V84ExecutionRequestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for file in (REQUEST, DOCUMENT):
            if file.is_symlink() or not file.is_file():
                raise RuntimeError("V84 request document unavailable or unsafe")
        cls.request = json.loads(REQUEST.read_text(encoding="utf-8"))

    def test_01_request_is_explicitly_non_authorizing(self):
        state = self.request
        self.assertEqual(state["schema_version"], 1)
        self.assertEqual(state["phase"], "03")
        self.assertEqual(state["step"], "V84")
        self.assertEqual(state["status"], "PENDING_EXPLICIT_OPERATOR_APPROVAL")
        self.assertEqual(state["target"], "fhc2")
        self.assertEqual(state["proposed_scope"], "READ_ONLY_FINAL_CHECKPOINT_VALIDATION")
        self.assertIs(state["independent_operator_decision_required"], True)
        for key in (
            "is_authorization", "approval_granted", "permit_created",
            "scientific_execution_started", "semantic_validation_complete",
            "training_authorized", "checkpoint_write_authorized",
            "blind_access_authorized", "final_publication_authorized",
            "independently_historically_pinned_checkpoint_sha256",
        ):
            with self.subTest(key=key):
                self.assertIs(state[key], False)
        self.assertIs(state["updated_controller_requires_new_fhc2_preflight"], True)

    def test_02_pins_match_exact_reviewed_sources(self):
        pins = {
            "frozen_protocol_blob":
                "phases/MINI-KUZAI-PHASE-03-V84-FROZEN-MATCHED-FLIP-SET-PROTOCOL-002.md",
            "pinned_controller_blob": "tools/v84_matched_flip_set_control.py",
            "pinned_approval_contract_blob": "tools/v84_permit_transition_contract.py",
            "pinned_gogit_producer_blob":
                "tools/public-audits/phase03_v84_scientific_aggregate_001.py",
        }
        for key, path in pins.items():
            with self.subTest(key=key):
                self.assertEqual(self.request[key], committed_blob(path))
        self.assertNotEqual(
            self.request["latest_readiness_historical_controller_blob"],
            self.request["pinned_controller_blob"],
        )

    def test_03_separate_approval_and_integrity_gates_required(self):
        state = self.request
        self.assertEqual(
            state["permit_path"],
            "automation/science/authorizations/V84-execute.json",
        )
        self.assertEqual(
            state["approval_receipt_path"],
            "reviews/v84-readonly-execution-authorization/APPROVAL-001.json",
        )
        required = {
            "EXPLICIT_V84_READONLY_OPERATOR_APPROVAL",
            "REVIEWED_COMMITTED_APPROVAL_RECEIPT_AND_PERMIT_PAIR",
            "CLEAN_SYNCHRONIZED_MAIN",
            "REFRESHED_FHC2_READONLY_PREFLIGHT_FOR_CURRENT_CONTROLLER",
            "THREE_CHECKPOINT_SHA256_BEFORE_AND_AFTER",
            "NO_ACTIVE_TRAINING_LOCK",
            "FROZEN_TRAIN_VALIDATION_SEPARATION_AND_9170_ALIGNED_POSITIONS",
            "V82_V83_REPLAY_AND_TWO_IDENTICAL_V84_PASSES",
            "NO_BLIND_NO_TRAINING_NO_CHECKPOINT_WRITES",
            "NUMERIC_ONLY_GOGIT_VERIFICATION",
        }
        self.assertEqual(set(state["prerequisites_before_execution"]), required)
        self.assertEqual(len(state["prerequisites_before_execution"]), len(required))

    def test_04_human_readable_scope_does_not_claim_approval(self):
        doc = DOCUMENT.read_text(encoding="utf-8")
        for phrase in (
            "PENDING EXPLICIT OPERATOR APPROVAL",
            "NOT AUTHORIZED",
            "not an approval",
            "TRAIN",
            "VALIDATION",
            "BLIND",
            "SHA-256",
            "GOGIT",
            "FHC2",
            "136 optimizer steps",
            "1,181,302",
            "two independent",
            "No permit or approval",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase.lower(), doc.lower())
        self.assertNotIn("training_authorized=true", doc.lower())


if __name__ == "__main__":
    unittest.main()
