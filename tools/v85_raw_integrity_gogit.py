#!/usr/bin/env python3
"""Explicit FHC2 hash-only check + history-only GOGIT receipt; no data transfer."""

import argparse
import base64
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import socket
import subprocess

REPO = Path("/root/GitHub-Mini-Kuzai/Mini-Kuzai")
REMOTE = "Kusanagi8200/Mini-Kuzai"
BRANCH = "design/v85-cpu-first-20261213"
BASE = "47053cea672558c6ac172083769fea4eb26ac61b"
PRODUCER_COMMIT = "318ab2433020624ccefb3d66704630e293690a94"
PRODUCER_PATH = "tools/v85_external_provenance_metadata.py"
PRODUCER_BLOB = "90de77614f5cf707d5008737ab7b6b2728cfe053"
REPORT_PATH = "reports/assistant-results/history/V85-EXTERNAL-RAW-TRAIN-INTEGRITY-001.json"
LATEST_BLOB = "b6b8c92e84d2ece33fab21fe6fda241743be25e3"
MARKER = "##### SECTION RESULTS FOR ASSISTANT ######"
EXPECTED = {
    "STEP_ID": "V85-EXTERNAL-RAW-TRAIN-INTEGRITY-001",
    "RAW_TRAIN_SHARDS_HASH_MATCH": "4",
    "RAW_TRAIN_SHARDS_EXPECTED": "4",
    "LOCAL_RAW_TRAIN_SOURCE_BYTES_MATCH": "1",
    "PARQUET_PARSED": "0",
    "UPSTREAM_TEST_ACCESS": "0",
    "LOCAL_POOL_ACCESS": "0",
    "DATA_TRANSFER": "0",
    "EXTERNAL_DATA_RELEASE_AUTHORIZED": "0",
    "TRAINING_STARTED": "0",
    "BLIND_ACCESS": "0",
    "SCIENTIFIC_EXECUTION": "0",
    "NEXT_ACTION": "VERIFY_DIRECT_KEEP_LOCATORS_AND_TRANSFORMATION",
}


class GuardError(RuntimeError):
    pass


def require(condition, code):
    if not condition:
        raise GuardError(code)


def run(args, code, payload=None):
    result = subprocess.run(args, cwd=REPO, input=payload, text=True,
                            capture_output=True, check=False)
    require(result.returncode == 0, code)
    return result.stdout.strip()


def git(*args):
    return run(["git", "-C", str(REPO), *args], "GIT_PREFLIGHT_FAILED")


def gh(method, endpoint, payload=None):
    args = ["gh", "api", "--method", method, f"repos/{REMOTE}/{endpoint}"]
    if payload is not None:
        args += ["--input", "-"]
    raw = run(args, "GITHUB_API_" + method + "_FAILED",
              None if payload is None else json.dumps(payload))
    return json.loads(raw)


def checked_receipt(stdout):
    lines = stdout.strip().splitlines()
    require(bool(lines) and lines[0] == MARKER, "RECEIPT_MARKER")
    fields = {}
    for line in lines[1:]:
        key, sep, value = line.partition("=")
        require(sep and key in EXPECTED and key not in fields,
                "RECEIPT_UNEXPECTED_FIELD")
        fields[key] = value
    require(fields == EXPECTED, "RECEIPT_EXPECTED_VALUES_MISMATCH")
    return fields


def report_content(fields):
    require(fields == EXPECTED, "UNVERIFIED_RECEIPT")
    metrics = {k: int(v) for k, v in EXPECTED.items()
               if k not in ("STEP_ID", "NEXT_ACTION")}
    report = {
        "schema_version": 1, "project": "Mini-Kuzai", "phase": "03",
        "step_id": EXPECTED["STEP_ID"], "step_status": "PASS",
        "status": "FHC2_RAW_TRAIN_BYTE_INTEGRITY_ONLY",
        "producer": PRODUCER_PATH, "producer_source_commit": PRODUCER_COMMIT,
        "producer_git_blob_sha": PRODUCER_BLOB,
        "evidence_origin": "FHC2_HASH_ONLY_TOOL_VERIFIED_STDOUT",
        "metrics": metrics,
        "private_conversation_data_included": False,
        "private_manifest_included": False,
        "next_action": EXPECTED["NEXT_ACTION"],
        "limitations": [
            "Only the four original TRAIN Parquet byte hashes were checked against public LFS pins.",
            "Exact DIRECT_KEEP locators and normalization are not yet verified.",
            "No external release permission or scientific execution.",
        ],
    }
    return json.dumps(report, indent=2, sort_keys=True) + "\n"


def publish(expected_head):
    require(socket.gethostname().split(".")[0] == "fhc2" and os.geteuid() == 0,
            "WRONG_HOST_OR_UID")
    require(re.fullmatch(r"[a-f0-9]{40}", expected_head) is not None,
            "INVALID_EXPECTED_HEAD")
    require(REPO.resolve(strict=True) == REPO and
            git("rev-parse", "--show-toplevel") == str(REPO), "WRONG_REPO")
    require(git("symbolic-ref", "--short", "HEAD") == "main" and
            git("rev-parse", "HEAD") == BASE and
            git("rev-parse", "origin/main") == BASE and
            not git("status", "--porcelain"), "LOCAL_MAIN_PREFLIGHT_MISMATCH")
    require(git("rev-parse", f"{PRODUCER_COMMIT}:{PRODUCER_PATH}") ==
            PRODUCER_BLOB, "PRODUCER_BLOB_MISMATCH")
    require(git("cat-file", "-t", expected_head) == "commit" and
            not git("ls-tree", expected_head, "--", REPORT_PATH),
            "REPORT_EXISTS_OR_HEAD_MISSING")
    require(git("rev-parse", f"{expected_head}:reports/assistant-results/latest.json")
            == LATEST_BLOB, "LATEST_POINTER_MISMATCH")
    require(gh("GET", "git/ref/heads/" + BRANCH)["object"]["sha"] == expected_head
            and gh("GET", "git/ref/heads/main")["object"]["sha"] == BASE,
            "REMOTE_HEAD_MISMATCH")
    source = git("show", f"{PRODUCER_COMMIT}:{PRODUCER_PATH}") + "\n"
    child = run(["python3", "-", "--local-train-hash-only"],
                "LOCAL_RAW_TRAIN_HASH_CHECK_FAILED", source)
    fields = checked_receipt(child)
    content = report_content(fields)
    # Back up the exact remote head before the history-only write, no force.
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    backup = "backup/v85-raw-train-receipt-" + stamp
    gh("POST", "git/refs", {"ref": "refs/heads/" + backup, "sha": expected_head})
    require(gh("GET", "git/ref/heads/" + backup)["object"]["sha"] == expected_head,
            "BACKUP_VERIFICATION_FAILED")
    require(gh("GET", "git/ref/heads/" + BRANCH)["object"]["sha"] == expected_head,
            "REMOTE_HEAD_CHANGED")
    base_tree = gh("GET", "git/commits/" + expected_head)["tree"]["sha"]
    tree = gh("POST", "git/trees", {"base_tree": base_tree, "tree": [{
        "path": REPORT_PATH, "mode": "100644", "type": "blob", "content": content,
    }]})["sha"]
    commit = gh("POST", "git/commits", {
        "message": "gogit: verify local original TRAIN shard byte integrity",
        "tree": tree, "parents": [expected_head],
    })["sha"]
    diff = gh("GET", f"compare/{expected_head}...{commit}")
    require(diff.get("ahead_by") == 1 and diff.get("behind_by") == 0 and
            len(diff.get("files", [])) == 1 and
            diff["files"][0]["filename"] == REPORT_PATH and
            diff["files"][0]["status"] == "added", "COMMIT_DIFF_MISMATCH")
    gh("PATCH", "git/refs/heads/" + BRANCH, {"sha": commit, "force": False})
    require(gh("GET", "git/ref/heads/" + BRANCH)["object"]["sha"] == commit,
            "PUSH_REMOTE_VERIFICATION_FAILED")
    result = gh("GET", f"contents/{REPORT_PATH}?ref={commit}")
    require(base64.b64decode(result["content"]).decode("utf-8") == content
            and gh("GET", "git/ref/heads/main")["object"]["sha"] == BASE,
            "REPORT_READBACK_OR_MAIN_MISMATCH")
    print(child)
    print("GOGIT_BACKUP=PASS")
    print("GOGIT_HISTORY_ONLY=PASS")
    print("GOGIT_REMOTE_VERIFIED=PASS")
    print("REPORT_COMMIT=" + commit)
    print("GOGIT=READY")


def self_test():
    sample = MARKER + "\n" + "\n".join(f"{k}={v}" for k, v in EXPECTED.items())
    data = json.loads(report_content(checked_receipt(sample)))
    require(data["metrics"]["RAW_TRAIN_SHARDS_HASH_MATCH"] == 4 and
            data["metrics"]["DATA_TRANSFER"] == 0 and
            data["metrics"]["SCIENTIFIC_EXECUTION"] == 0, "SELF_TEST_REPORT")
    for bad in (sample.replace("HASH_MATCH=4", "HASH_MATCH=3"),
                sample + "\nPRIVATE_FIELD=x",
                sample + "\nTRAINING_STARTED=0",
                sample.replace(MARKER, "wrong marker")):
        try:
            checked_receipt(bad)
        except GuardError:
            pass
        else:
            raise GuardError("SELF_TEST_FAILED_TO_REJECT")
    print("SYNTHETIC_GOGIT_RECEIPT_SELF_TEST=PASS")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--self-test", action="store_true")
    mode.add_argument("--publish", metavar="EXPECTED_DRAFT_HEAD")
    args = parser.parse_args()
    try:
        if args.self_test:
            self_test()
        else:
            publish(args.publish)
    except GuardError as exc:
        print(MARKER)
        print("GOGIT_STATUS=NOT_CONFIRMED")
        print("ERROR_CODE=" + str(exc))
        raise SystemExit(1) from None
    except Exception as exc:
        print(MARKER)
        print("GOGIT_STATUS=NOT_CONFIRMED")
        print("ERROR_TYPE=" + type(exc).__name__)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
