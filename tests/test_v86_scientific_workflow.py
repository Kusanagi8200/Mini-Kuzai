#!/usr/bin/env python3
"""No real input: synthetic gate, byte-reader, reference and aggregate tests."""
import copy
import json
import unittest
from pathlib import Path
import tempfile

import torch
from mini_kuzai import phase03_conversation as conv, phase03_segmentation as seg, tokenizer_v56 as tok
from tools import v86_scientific_gate as gate
from tools import v86_scientific_runner as runner
from tools import v86_scientific_aggregate as agg
from tools import v86_controlled_cpu_preflight as pre


def fake_permit():
    impl, freeze, parent, auth = [c * 40 for c in "abcd"]
    f, p, r = [c * 64 for c in "ef1"]
    env = {"GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted",
           "GITHUB_REPOSITORY": "Kusanagi8200/Mini-Kuzai", "GITHUB_EVENT_NAME": "workflow_dispatch",
           "GITHUB_REF": "refs/heads/main", "GITHUB_ACTOR": "Kusanagi8200",
           "GITHUB_TRIGGERING_ACTOR": "Kusanagi8200", "GITHUB_RUN_ATTEMPT": "1",
           "GITHUB_SHA": auth, "V86_AUTH_COMMIT": auth, "V86_FREEZE_COMMIT": freeze,
           "V86_FREEZE_SHA256": f, "V86_PERMIT_SHA256": p}
    permit = {"schema_version": 1, "step": "V86", "status": "AUTHORIZED_CONTROLLED_SCIENTIFIC_ONLY",
              "scope": gate.SCOPE, "authorized_by": "Kusanagi8200", "implementation_commit": impl,
              "freeze_commit": freeze, "freeze_sha256": f, "approved_parent_commit": parent,
              "start_receipt_sha256": r, "scientific_execution_authorized": True, "max_replicas": 2,
              **{k: False for k in gate.FORBIDDEN}}
    return permit, {"implementation_commit": impl}, f, p, r, env


class GateTests(unittest.TestCase):
    def test_synthetic_permit_contract(self):
        gate.verify_permit(*fake_permit())

    def test_permit_negative(self):
        for key, value in [("scientific_execution_authorized", False), ("training_authorized", True),
                           ("blind_authorized", True), ("checkpoint_authorized", True),
                           ("external_pool_authorized", True), ("cache_authorized", True),
                           ("raw_publication_authorized", True), ("freeze_sha256", "0"*64),
                           ("implementation_commit", "0"*40), ("start_receipt_sha256", "0"*64),
                           ("max_replicas", 3), ("status", "PENDING")]:
            args = fake_permit()
            args[0][key] = value
            with self.subTest(key=key), self.assertRaises(gate.GateError):
                gate.verify_permit(*args)

    def test_dispatch_negative(self):
        for key, value in [("GITHUB_EVENT_NAME", "pull_request"), ("GITHUB_REF", "refs/heads/other"),
                           ("GITHUB_ACTOR", "other"), ("GITHUB_TRIGGERING_ACTOR", "other"),
                           ("GITHUB_RUN_ATTEMPT", "2"), ("V86_AUTH_COMMIT", "0"*40),
                           ("V86_FREEZE_COMMIT", "0"*40), ("V86_PERMIT_SHA256", "0"*64),
                           ("RUNNER_ENVIRONMENT", "self-hosted"), ("V86_FREEZE_SHA256", "")]:
            args = fake_permit()
            args[-1][key] = value
            with self.subTest(key=key), self.assertRaises(gate.GateError):
                gate.verify_permit(*args)


class SyntheticReaderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.entries = []
        self.tok = tok.ByteBPETokenizer(pretokenizer="whitespace",
                                       merges=[tok.MergeRule(*r) for r in pre.RULES])
        self.rows = pre.fixtures()
        for split, data in self.rows.items():
            for n, (rid, gid, messages) in enumerate(data):
                row = {"id": rid, "group_id": gid, "split": split, "messages": messages}
                self.add(f"data/phase-03/{split}/{split}-fixture-{n}.jsonl", split,
                         gate.canonical(row), records=1)
        self.add("data/phase-03/tokenizers/tokenizer-v56-final.json", "tokenizer",
                 gate.canonical(self.tok.to_dict()))

    def add(self, path, split, raw, **extra):
        f = self.root / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(raw)
        self.entries.append({"path": path, "split": split, "git_blob_sha": gate.blob(raw),
                             "sha256": gate.sha(raw), **extra})

    def test_full_synthetic_reader_and_compare(self):
        values, digest = runner.read_entries(self.root, self.entries)
        self.assertRegex(digest, gate.SHA256)
        rows, value = runner.parse_entries(values)
        self.assertEqual(rows, self.rows)
        totals, batches = runner.compare(rows, value, torch, conv, seg, tok, self.tok.vocab_size)
        self.assertEqual(totals["train"]["segments"], 12)
        self.assertEqual(totals["train"]["exposure"], 5555)
        self.assertEqual(totals["validation"]["exposure"], 68)
        self.assertEqual(batches["batch_1"]["terminal"], 12)
        self.assertEqual(batches["batch_8"]["intermediate"], 6)
        self.assertEqual(batches["batch_8"]["batches"], 2)
        self.assertEqual(batches["batch_1"]["array_mismatches"], 0)

    def test_extra_file_rejected(self):
        (self.root / "data" / "unapproved").write_text("invented")
        with self.assertRaises(gate.GateError):
            runner.read_entries(self.root, self.entries)

    def test_changed_file_rejected(self):
        (self.root / self.entries[0]["path"]).write_text("invented change")
        with self.assertRaises(gate.GateError):
            runner.read_entries(self.root, self.entries)

    def test_sha_mismatch_rejected(self):
        self.entries[0]["sha256"] = "0"*64
        with self.assertRaises(gate.GateError):
            runner.read_entries(self.root, self.entries)

    def test_cross_split_rejected(self):
        rows = copy.deepcopy(self.rows)
        rows["validation"] = [rows["train"][0]]
        with self.assertRaises(RuntimeError):
            runner.compare(rows, self.tok.to_dict(), torch, conv, seg, tok, self.tok.vocab_size)


class AggregateTests(unittest.TestCase):
    def test_synthetic_metadata_summary_and_tamper(self):
        # Invented aggregate metadata only, not a measured result.
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root)
            env = {"GITHUB_SHA": "a"*40, "V86_FREEZE_SHA256": "b"*64,
                   "V86_PERMIT_SHA256": "c"*64, "GITHUB_RUN_ID": "1"}
            data = {"schema_version": 1, "step_id": "V86-CONTROLLED-SCIENTIFIC-EXECUTION-001",
                    "scope": gate.SCOPE, "status": "CONTROLLED_REFERENCE_PARITY_PASS",
                    "source_commit": env["GITHUB_SHA"], "freeze_sha256": env["V86_FREEZE_SHA256"],
                    "permit_sha256": env["V86_PERMIT_SHA256"], "input_manifest_sha256": "d"*64,
                    "run_id": 1, "run_attempt": 1,
                    "runtime": {"torch": "2.6.0+cpu", "cuda": False},
                    "metrics": {**runner.EXPECTED, "file_blob_matches": 38, "frozen_sha256_matches": 20,
                                "input_sha256_calculated": 38, "split_disjoint_pass": 1, "source_pin_pass": 1,
                                "array_parity_pass": 1, **runner.FLAGS}}
            for n in (1, 8):
                data["metrics"][f"batch_{n}"] = {"exposure": 24539, "predicted": 24432, "terminal": 107,
                                                "intermediate": 1, "batches": (107+n-1)//n,
                                                "array_mismatches": 0}
            for i in (1, 2):
                p = directory / f"v86-controlled-{i}"
                p.mkdir()
                raw = gate.canonical({**data, "replica": i})
                (p/"result.json").write_bytes(raw)
                (p/"result.json.sha256").write_text(f"{gate.sha(raw)}  result.json\n")
            self.assertEqual(agg.verify_pair(directory, env)["replicas_verified"], 2)
            (directory/"v86-controlled-1"/"result.json.sha256").write_text("corrupt")
            with self.assertRaises(gate.GateError):
                agg.verify_pair(directory, env)


if __name__ == "__main__":
    torch.set_num_threads(1)
    unittest.main()
