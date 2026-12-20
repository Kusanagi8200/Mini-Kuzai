#!/usr/bin/env python3
"""Validate two synthetic-only V86 artifacts; never read corpus or model files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re

FLAGS = ("SCIENTIFIC_EXECUTION", "TRAINING_AUTHORIZED", "TRAINING_STARTED",
         "BLIND_ACCESS", "CHECKPOINT_ACCESS", "EXTERNAL_POOL_ACCESS", "REAL_CORPUS_ACCESS")
SHA = re.compile(r"[0-9a-f]{64}\Z")
COMMIT = re.compile(r"[0-9a-f]{40}\Z")
KEYS = {"schema_version", "step_id", "scope", "status", "source_commit", "pr_head",
        "run_id", "run_attempt", "replica", "runtime", "sources_sha256",
        "historical_git_blobs", "metrics"}


def require(condition, code):
    if not condition:
        raise RuntimeError(code)


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path, replica):
    require(path.is_dir() and not path.is_symlink() and
            {p.name for p in path.iterdir()} == {"replica.json", "replica.json.sha256"}, "ARTIFACT_FILES")
    source = path / "replica.json"
    sidecar = path / "replica.json.sha256"
    require(all(p.is_file() and not p.is_symlink() and p.stat().st_size <= 65536
                for p in (source, sidecar)), "ARTIFACT_SIZE")
    raw = source.read_bytes()
    digest = sha(raw)
    require(sidecar.read_text(encoding="ascii") == f"{digest}  replica.json\n", "ARTIFACT_SHA256")
    j = json.loads(raw)
    require(raw == canonical(j) and set(j) == KEYS and j["schema_version"] == 1
            and j["step_id"] == "V86-CONTROLLED-CPU-WORKFLOW-PREFLIGHT-001"
            and j["scope"] == "SYNTHETIC_ONLY" and j["status"] == "ENGINEERING_PREFLIGHT_PASS"
            and j["replica"] == replica and j["run_id"] == int(os.environ["GITHUB_RUN_ID"])
            and j["run_attempt"] == int(os.environ["GITHUB_RUN_ATTEMPT"])
            and j["source_commit"] == os.environ["GITHUB_SHA"]
            and j["pr_head"] == os.environ["V86_PR_HEAD"], "ARTIFACT_IDENTITY")
    require(all(COMMIT.fullmatch(j[k]) for k in ("source_commit", "pr_head")), "COMMIT_SHAPE")
    require(len(j["sources_sha256"]) == 12 and len(j["historical_git_blobs"]) == 8
            and all(SHA.fullmatch(v) for v in j["sources_sha256"].values())
            and all(COMMIT.fullmatch(v) for v in j["historical_git_blobs"].values()), "SOURCE_SHAPE")
    m = j["metrics"]
    require(set(m) == {"train", "validation", "batch_1", "batch_8", "negative_checks",
                      "source_scope_pass", "array_parity_pass", "split_disjoint_pass",
                      "exact_context_pass", "remainder_batch_pass", *FLAGS}, "METRIC_SCHEMA")
    require(all(type(m[k]) is int and m[k] == 0 for k in FLAGS), "SAFETY_FLAGS")
    require(all(m[k] == 1 for k in ("source_scope_pass", "array_parity_pass", "split_disjoint_pass",
                                    "exact_context_pass", "remainder_batch_pass")) and
            m["negative_checks"] == 8, "CHECK_FLAGS")
    for split in ("train", "validation"):
        v = m[split]
        require(set(v) == {"records", "segments", "exposure", "lexical", "predicted"}
                and all(type(x) is int and x > 0 for x in v.values())
                and v["exposure"] == v["lexical"] + 2 * v["segments"]
                and v["predicted"] == v["exposure"] - v["segments"], "TOKEN_COUNTS")
    for size in (1, 8):
        v = m[f"batch_{size}"]
        require(set(v) == {"exposure", "predicted", "terminal", "intermediate", "batches", "array_mismatches"}
                and all(type(x) is int and x >= 0 for x in v.values())
                and v["exposure"] == m["train"]["exposure"]
                and v["predicted"] == m["train"]["predicted"]
                and v["terminal"] == m["train"]["segments"] and v["array_mismatches"] == 0
                and v["batches"] == (v["terminal"] + size - 1) // size, "MASK_COUNTS")
    require(m["batch_1"]["intermediate"] == m["batch_8"]["intermediate"] > 0
            and m["train"]["segments"] % 8 != 0, "SCHEDULE_COUNTS")
    require(j["runtime"]["torch"] == "2.6.0+cpu" and not j["runtime"]["cuda"], "RUNTIME")
    return j, digest


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--directory", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    require(os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted", "HOSTED_ONLY")
    require({x.name for x in a.directory.iterdir()} == {"v86-preflight-1", "v86-preflight-2"}, "REPLICA_SET")
    r1, d1 = load(a.directory / "v86-preflight-1", 1)
    r2, d2 = load(a.directory / "v86-preflight-2", 2)
    require({k: v for k, v in r1.items() if k != "replica"} ==
            {k: v for k, v in r2.items() if k != "replica"}, "INDEPENDENT_REPLICA_MISMATCH")
    require(d1 != d2, "REPLICA_DIGESTS")
    report = {k: v for k, v in r1.items() if k != "replica"}
    report["replicas_verified"] = 2
    report["replica_sha256"] = [d1, d2]
    report["next_action"] = "REVIEW_AND_FREEZE_V86_CONTROLLED_EXECUTION_WORKFLOW"
    raw = canonical(report)
    require(not a.output.exists(), "OUTPUT_EXISTS")
    a.output.write_bytes(raw)
    a.output.with_suffix(".json.sha256").write_text(f"{sha(raw)}  {a.output.name}\n", encoding="ascii")
    print("V86_GOGIT_JSON=" + raw.decode().strip())
    print("V86_GOGIT_SHA256=" + sha(raw))


if __name__ == "__main__":
    main()
