#!/usr/bin/env python3
"""Validate the two gated V86 controlled aggregate reports, not the corpus."""
import argparse
import json
import os
from pathlib import Path

from tools import v86_scientific_gate as gate
from tools.v86_scientific_runner import EXPECTED, FLAGS


def verify_pair(directory, env):
    gate.require({p.name for p in directory.iterdir()} == {"v86-controlled-1", "v86-controlled-2"}, "REPLICA_SET")
    results, hashes = [], []
    for i in (1, 2):
        folder = directory / f"v86-controlled-{i}"
        gate.require(not folder.is_symlink() and {p.name for p in folder.iterdir()} ==
                     {"result.json", "result.json.sha256"}, "ARTIFACT_SET")
        raw = gate.read_regular(folder, "result.json", 65536)
        h = gate.sha(raw)
        gate.require(gate.read_regular(folder, "result.json.sha256", 1024).decode("ascii") ==
                     f"{h}  result.json\n", "SIDECAR")
        j = json.loads(raw)
        gate.require(gate.canonical(j) == raw and set(j) ==
                     {"schema_version", "step_id", "scope", "status", "source_commit", "freeze_sha256",
                      "permit_sha256", "input_manifest_sha256", "replica", "run_id", "run_attempt",
                      "runtime", "metrics"}, "REPORT_SCHEMA")
        gate.require(j["schema_version"] == 1 and j["step_id"] == "V86-CONTROLLED-SCIENTIFIC-EXECUTION-001"
                     and j["scope"] == gate.SCOPE and j["status"] == "CONTROLLED_REFERENCE_PARITY_PASS" and
                     j["source_commit"] == env["GITHUB_SHA"] and j["freeze_sha256"] == env["V86_FREEZE_SHA256"]
                     and j["permit_sha256"] == env["V86_PERMIT_SHA256"] and j["replica"] == i and
                     j["run_id"] == int(env["GITHUB_RUN_ID"]) and j["run_attempt"] == 1 and
                     gate.SHA256.fullmatch(j["input_manifest_sha256"]), "REPORT_IDENTITY")
        m = j["metrics"]
        gate.require(set(m) == {"train", "validation", "batch_1", "batch_8", "file_blob_matches",
                                "frozen_sha256_matches", "input_sha256_calculated", "split_disjoint_pass",
                                "source_pin_pass", "array_parity_pass", *FLAGS}, "METRICS_SCHEMA")
        gate.require(all(type(m[k]) is int and m[k] == 0 for k in FLAGS) and
                     m["train"] == EXPECTED["train"] and m["validation"] == EXPECTED["validation"] and
                     (m["file_blob_matches"], m["frozen_sha256_matches"], m["input_sha256_calculated"]) ==
                     (38, 20, 38) and all(m[k] == 1 for k in
                     ("split_disjoint_pass", "source_pin_pass", "array_parity_pass")), "METRIC_COUNTS")
        for size in (1, 8):
            b = m[f"batch_{size}"]
            gate.require(set(b) == {"exposure", "predicted", "terminal", "intermediate", "batches", "array_mismatches"}
                         and all(type(x) is int and x >= 0 for x in b.values()) and
                         b["exposure"] == m["train"]["exposure"] and b["predicted"] == m["train"]["predicted"] and
                         b["terminal"] == m["train"]["segments"] and b["array_mismatches"] == 0 and
                         b["batches"] == (b["terminal"] + size - 1) // size, "MASK_COUNTS")
        gate.require(m["batch_1"]["intermediate"] == m["batch_8"]["intermediate"] and
                     j["runtime"]["torch"] == "2.6.0+cpu" and j["runtime"]["cuda"] is False, "RUNTIME_OR_MASK")
        results.append({k: v for k, v in j.items() if k != "replica"})
        hashes.append(h)
    gate.require(results[0] == results[1] and hashes[0] != hashes[1], "REPLICA_PARITY")
    return {**results[0], "replicas_verified": 2, "replica_sha256": hashes,
            "next_action": "REVIEW_AUTHORIZED_V86_SCIENTIFIC_RESULTS"}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--directory", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    gate.authorize()
    gate.require(a.output.resolve().parent == Path(os.environ["RUNNER_TEMP"]).resolve() and
                 not a.output.exists(), "TEMP_OUTPUT_ONLY")
    raw = gate.canonical(verify_pair(a.directory, os.environ))
    a.output.write_bytes(raw)
    a.output.with_suffix(".json.sha256").write_text(f"{gate.sha(raw)}  {a.output.name}\n", encoding="ascii")
    print("V86_GOGIT_JSON=" + raw.decode().strip())
    print("V86_GOGIT_SHA256=" + gate.sha(raw))


if __name__ == "__main__":
    main()
