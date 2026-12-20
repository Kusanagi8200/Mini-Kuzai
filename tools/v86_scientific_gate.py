#!/usr/bin/env python3
"""Fail-closed metadata-only gate for V86. Never opens a corpus file."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
FREEZE = "config/v86-scientific-freeze-001.json"
PERMIT = "config/v86-execution-authorization-001.json"
ALLOWLIST = "config/v85-controlled-cpu-allowlist.json"
REQUEST = "automation/dev-flow/requests/V86-start.json"
RECEIPT = "automation/dev-flow/receipts/V86-start.json"
PREFLIGHT = "reports/assistant-results/history/V86-CONTROLLED-CPU-WORKFLOW-PREFLIGHT-001.json"
ALLOWLIST_SHA = "262a9c5d9da852b8af639a961b4b5ce2e4ee8ad9c2e2b09f6fd8672096025208"
CORE = (
    "tools/v86_scientific_gate.py",
    "tools/v86_scientific_runner.py",
    "tools/v86_scientific_aggregate.py",
    "tests/test_v86_scientific_workflow.py",
    ".github/workflows/v86-controlled-scientific-execution.yml",
    ".github/workflows/v86-scientific-freeze-review.yml",
    "docs/V86-CONTROLLED-SCIENTIFIC-WORKFLOW-001.md",
    "tools/v86_controlled_cpu_preflight.py",
    "tools/v86_controlled_cpu_preflight_aggregate.py",
    ".github/workflows/v86-controlled-cpu-preflight.yml",
    "docs/V86-CONTROLLED-CPU-WORKFLOW-PREFLIGHT-001.md",
    "config/v85-controlled-cpu-allowlist.json",
    "config/v85-cpu-tensor-requirements.txt",
    "docs/V86-CONTROLLED-BOUNDARY-PROTOCOL-001.md",
    "automation/dev-flow/requests/V86-start.json",
    "automation/dev-flow/receipts/V86-start.json",
    "reports/assistant-results/history/V86-CONTROLLED-CPU-WORKFLOW-PREFLIGHT-001.json",
    "mini_kuzai/tokenizer_v56.py",
    "mini_kuzai/phase03_conversation.py",
    "mini_kuzai/phase03_segmentation.py",
    "mini_kuzai/phase03_v62_trainer.py",
)
FULL_SHA = re.compile(r"[0-9a-f]{40}\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
SCOPE = "CONTROLLED_TRAIN_VALIDATION_ONLY"
FORBIDDEN = ("training_authorized", "blind_authorized", "checkpoint_authorized",
             "external_pool_authorized", "raw_publication_authorized", "cache_authorized")
PERMIT_KEYS = {"schema_version", "step", "status", "scope", "authorized_by",
               "implementation_commit", "freeze_commit", "freeze_sha256", "approved_parent_commit",
               "start_receipt_sha256", "scientific_execution_authorized", "max_replicas", *FORBIDDEN}


class GateError(RuntimeError):
    pass


def require(condition, code):
    if not condition:
        raise GateError(code)


def canonical(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


def read_regular(root, name, maximum=1024 * 1024):
    path = root / name
    require(not Path(name).is_absolute() and ".." not in Path(name).parts and
            path.resolve(strict=False) == path and path.is_file() and not path.is_symlink(),
            "UNSAFE_OR_MISSING_FILE")
    require(path.stat().st_size <= maximum, "FILE_SIZE_LIMIT")
    return path.read_bytes()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True, stderr=subprocess.DEVNULL).strip()


def ancestor(a, b):
    return subprocess.run(["git", "merge-base", "--is-ancestor", a, b], cwd=ROOT,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def require_hosted(env):
    require(env.get("GITHUB_ACTIONS") == "true" and env.get("RUNNER_ENVIRONMENT") == "github-hosted",
            "HOSTED_ONLY")


def require_dispatch(env):
    require_hosted(env)
    require(env.get("GITHUB_REPOSITORY") == "Kusanagi8200/Mini-Kuzai" and
            env.get("GITHUB_EVENT_NAME") == "workflow_dispatch" and env.get("GITHUB_REF") == "refs/heads/main",
            "MANUAL_MAIN_ONLY")
    require(env.get("GITHUB_ACTOR") == env.get("GITHUB_TRIGGERING_ACTOR") == "Kusanagi8200", "OPERATOR_ONLY")
    require(env.get("GITHUB_RUN_ATTEMPT") == "1", "NO_RERUN")
    require(FULL_SHA.fullmatch(env.get("V86_AUTH_COMMIT", "")) and
            env["V86_AUTH_COMMIT"] == env.get("GITHUB_SHA"), "AUTH_COMMIT")
    require(FULL_SHA.fullmatch(env.get("V86_FREEZE_COMMIT", "")) and
            SHA256.fullmatch(env.get("V86_FREEZE_SHA256", "")) and
            SHA256.fullmatch(env.get("V86_PERMIT_SHA256", "")), "INPUT_DIGESTS")


def verify_permit(permit, freeze, freeze_digest, permit_digest, receipt_digest, env):
    require_dispatch(env)
    require(set(permit) == PERMIT_KEYS and permit["schema_version"] == 1 and
            permit["step"] == "V86" and permit["status"] == "AUTHORIZED_CONTROLLED_SCIENTIFIC_ONLY" and
            permit["scope"] == SCOPE and permit["authorized_by"] == "Kusanagi8200" and
            permit["scientific_execution_authorized"] is True and permit["max_replicas"] == 2,
            "PERMIT_SCHEMA")
    require(all(permit[key] is False for key in FORBIDDEN), "FORBIDDEN_SCOPE")
    require(all(FULL_SHA.fullmatch(permit[x]) for x in
                ("implementation_commit", "freeze_commit", "approved_parent_commit")), "PERMIT_COMMIT")
    require(permit["implementation_commit"] == freeze["implementation_commit"] and
            permit["freeze_commit"] == env["V86_FREEZE_COMMIT"] and
            permit["freeze_sha256"] == freeze_digest == env["V86_FREEZE_SHA256"] and
            permit_digest == env["V86_PERMIT_SHA256"] and
            permit["start_receipt_sha256"] == receipt_digest, "PERMIT_BINDING")


def worktree_files():
    files = set()
    for folder, dirs, names in os.walk(ROOT):
        if Path(folder) == ROOT:
            dirs[:] = [d for d in dirs if d != ".git"]
            names = [n for n in names if n != ".git"]
        for n in dirs + names:
            require(not (Path(folder) / n).is_symlink(), "WORKTREE_SYMLINK")
        for n in names:
            files.add((Path(folder) / n).relative_to(ROOT).as_posix())
    return files


def verify_scope_metadata():
    raw = read_regular(ROOT, ALLOWLIST)
    require(sha(raw) == ALLOWLIST_SHA, "ALLOWLIST_SHA256")
    scope = json.loads(raw)
    require(scope["base_commit"] == "47053cea672558c6ac172083769fea4eb26ac61b" and
            all(scope[k] is False for k in ("training_authorized", "scientific_execution_authorized",
                                          "public_external_pool_authorized", "blind_authorized")), "ALLOWLIST_GATE")
    entries = scope["data_files"]
    require(len(entries) == len({e["path"] for e in entries}) == 38, "ALLOWLIST_CARDINALITY")
    counts = {"train": 0, "validation": 0, "tokenizer": 0}
    for e in entries:
        split, path = e["split"], e["path"]
        require(split in counts and FULL_SHA.fullmatch(e["git_blob_sha"]), "ENTRY_TYPE")
        if split == "tokenizer":
            require(path == "data/phase-03/tokenizers/tokenizer-v56-final.json", "TOKENIZER_PATH")
        else:
            require(re.fullmatch(r"data/phase-03/" + split + r"/" + split + r"-[a-z0-9.-]+\.jsonl", path),
                    "DATA_PATH")
        require(git("ls-tree", "HEAD", "--", path) ==
                f"100644 blob {e['git_blob_sha']}\t{path}", "DATA_TREE_METADATA_PIN")
        counts[split] += 1
    require(counts == {"train": 19, "validation": 18, "tokenizer": 1}, "SPLIT_FILE_COUNTS")
    require(sum("sha256" in e for e in entries) == 20 and
            all(SHA256.fullmatch(e["sha256"]) for e in entries if "sha256" in e), "DATA_SHA_PINS")
    return scope


def verify_historical_evidence():
    rq = read_regular(ROOT, REQUEST)
    request = json.loads(rq)
    receipt = json.loads(read_regular(ROOT, RECEIPT))
    require(request == {"schema_version": 1, "command": "START-DEV-FLOW", "step": "V86"}
            and all(receipt.get(k) == v for k, v in request.items()) and
            receipt["request_sha256"] == sha(rq) and receipt["status"] == "PUBLISHED" and
            receipt["github_url"] == "https://github.com/Kusanagi8200/Mini-Kuzai/discussions/45", "START_RECEIPT")
    pre = json.loads(read_regular(ROOT, PREFLIGHT))
    require(pre["step_id"] == "V86-CONTROLLED-CPU-WORKFLOW-PREFLIGHT-001" and
            pre["step_status"] == "PASS" and pre["metrics"]["V86_HOSTED_REPLICAS_PASS"] == 2 and
            pre["metrics"]["V86_ARRAY_MISMATCHES"] == 0 and
            pre["metrics"]["REAL_CORPUS_ACCESS"] == 0 and pre["metrics"]["SCIENTIFIC_EXECUTION"] == 0,
            "PREFLIGHT_EVIDENCE")


def verify_freeze():
    raw = read_regular(ROOT, FREEZE)
    freeze = json.loads(raw)
    require(set(freeze) == {"schema_version", "step", "status", "scope", "implementation_commit",
                           "source_pins", "controlled_allowlist_sha256", "preflight_report_blob",
                           "scientific_execution_authorized", "training_authorized", "blind_access"},
            "FREEZE_SCHEMA")
    require(freeze["schema_version"] == 1 and freeze["step"] == "V86" and
            freeze["status"] == "IMPLEMENTATION_FROZEN_EXECUTION_NOT_AUTHORIZED" and freeze["scope"] == SCOPE and
            freeze["scientific_execution_authorized"] is False and freeze["training_authorized"] is False and
            freeze["blind_access"] is False and freeze["controlled_allowlist_sha256"] == ALLOWLIST_SHA and
            freeze["preflight_report_blob"] == "5b74c80eefbd6559b441029e790c28a0f08c05b7", "FREEZE_STATE")
    impl = freeze["implementation_commit"]
    require(FULL_SHA.fullmatch(impl) and ancestor(impl, git("rev-parse", "HEAD")), "IMPLEMENTATION_COMMIT")
    pins = freeze["source_pins"]
    require(set(pins) == set(CORE), "FREEZE_PIN_SET")
    for path, pin in pins.items():
        require(set(pin) == {"git_blob_sha", "sha256"}, "PIN_SCHEMA")
        raw_file = read_regular(ROOT, path)
        require(blob(raw_file) == pin["git_blob_sha"] == git("rev-parse", f"{impl}:{path}") and
                sha(raw_file) == pin["sha256"], "SOURCE_PIN_MISMATCH")
    return freeze, sha(raw)


def checked_metadata(allow_permit=False, allow_data=False):
    require_hosted(os.environ)
    expected = set(CORE)
    if (ROOT / FREEZE).is_file():
        expected.add(FREEZE)
    if allow_permit:
        expected.add(PERMIT)
    if allow_data:
        expected.update(e["path"] for e in verify_scope_metadata()["data_files"])
    require(worktree_files() == expected, "CHECKOUT_SCOPE")
    if not allow_data:
        require(not (ROOT / "data").exists(), "DATA_PRESENT_BEFORE_GATE")
    require(not (ROOT / "mini_kuzai/__init__.py").exists(), "PACKAGE_INITIALIZER")
    require(git("rev-parse", "HEAD") == os.environ["GITHUB_SHA"] and
            not git("status", "--porcelain"), "CHECKOUT_INTEGRITY")
    verify_historical_evidence()
    return verify_scope_metadata()


def authorize(allow_data=False):
    require_dispatch(os.environ)
    require((ROOT / PERMIT).is_file(), "PERMIT_ABSENT")
    allowed = checked_metadata(allow_permit=True, allow_data=allow_data)
    freeze, freeze_digest = verify_freeze()
    permit_raw = read_regular(ROOT, PERMIT)
    permit = json.loads(permit_raw)
    verify_permit(permit, freeze, freeze_digest, sha(permit_raw),
                  sha(read_regular(ROOT, RECEIPT)), os.environ)
    current = git("rev-parse", "HEAD")
    parent = permit["approved_parent_commit"]
    fc = permit["freeze_commit"]
    require(git("rev-list", "--parents", "-n", "1", current).split() == [current, parent]
            and git("diff", "--name-only", parent, current) == PERMIT, "PERMIT_ONLY_COMMIT")
    require(ancestor(freeze["implementation_commit"], fc) and ancestor(fc, parent) and
            git("rev-parse", f"{fc}:{FREEZE}") == blob(read_regular(ROOT, FREEZE)), "FREEZE_COMMIT_BINDING")
    return allowed, freeze_digest, sha(permit_raw)


def check_unique_dispatch():
    # At most the first manual run for this exact permit commit is eligible.
    require_dispatch(os.environ)
    raw = subprocess.check_output(
        ["gh", "api", "--method", "GET",
         "repos/Kusanagi8200/Mini-Kuzai/actions/workflows/v86-controlled-scientific-execution.yml/runs",
         "-f", "event=workflow_dispatch", "-f", f"head_sha={os.environ['GITHUB_SHA']}",
         "-f", "per_page=100"], text=True, stderr=subprocess.DEVNULL)
    runs = json.loads(raw)
    require(runs["total_count"] <= 100 and len(runs["workflow_runs"]) == runs["total_count"],
            "DISPATCH_HISTORY_INCOMPLETE")
    ids = {int(r["id"]) for r in runs["workflow_runs"]}
    require(ids == {int(os.environ["GITHUB_RUN_ID"])}, "DUPLICATE_DISPATCH")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--closed-review", action="store_true")
    mode.add_argument("--authorize", action="store_true")
    mode.add_argument("--unique-dispatch", action="store_true")
    parser.add_argument("--paths-output", type=Path)
    args = parser.parse_args()
    if args.closed_review:
        require(not (ROOT / PERMIT).exists(), "REVIEW_PERMIT_PRESENT")
        checked_metadata()
        if (ROOT / FREEZE).exists():
            freeze, digest = verify_freeze()
            print("V86_FREEZE_SHA256=" + digest)
            print("V86_FREEZE_IMPLEMENTATION=" + freeze["implementation_commit"])
        # Actual entrypoint must fail with no permit before any metadata/data access.
        try:
            authorize()
        except GateError:
            print("V86_CLOSED_GATE=PASS")
        else:
            raise GateError("UNAUTHORIZED_REVIEW_PASSED")
        print("V86_DATA_BLOB_METADATA_PINS=38")
        print("V86_REAL_CORPUS_ACCESS=0")
    elif args.unique_dispatch:
        check_unique_dispatch()
        print("V86_UNIQUE_DISPATCH=PASS")
    else:
        scope, _, _ = authorize()
        if args.paths_output:
            output = args.paths_output
            require(output.resolve().parent == Path(os.environ["RUNNER_TEMP"]).resolve()
                    and not output.exists(), "PATH_OUTPUT")
            output.write_text("".join("/" + e["path"] + "\n" for e in scope["data_files"]), encoding="ascii")
        print("V86_AUTHORIZATION=PASS")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Fixed code or exception class only; never output source content.
        print("V86_GATE=BLOCKED")
        print("V86_GATE_ERROR=" + (str(exc) if isinstance(exc, GateError) else type(exc).__name__))
        sys.exit(1)
