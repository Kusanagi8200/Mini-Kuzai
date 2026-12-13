#!/usr/bin/env python3
"""Read-only GOGIT audit of one explicitly selected public GitHub CPU matrix run.

The historical pinned PR #18 importer remains unchanged. This generalized
producer requires MINI_KUZAI_CI_RUN_ID, validates run/job/artifact provenance,
and emits only allowlisted numeric totals. It never starts a job, trains,
accesses BLIND/checkpoints, commits, or publishes by itself.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = "Kusanagi8200/Mini-Kuzai"
WORKFLOW = ".github/workflows/ci-public-cpu-matrix.yml"
LANES = ("schema", "evidence", "safety")
ARTIFACTS = {**{lane: f"mini-kuzai-cpu-{lane}" for lane in LANES}, "aggregate": "mini-kuzai-cpu-summary"}
MARKER = "##### SECTION RESULTS FOR ASSISTANT ######"
COMMIT_RE = re.compile(r"[0-9a-f]{40}\Z")
RUN_RE = re.compile(r"[1-9][0-9]{0,15}\Z")


def required_run_id() -> int:
    raw = os.environ.get("MINI_KUZAI_CI_RUN_ID", "")
    if RUN_RE.fullmatch(raw) is None:
        raise RuntimeError("Set MINI_KUZAI_CI_RUN_ID to a specific numeric GitHub run ID")
    return int(raw)


def gh(*args: str) -> str:
    try:
        result = subprocess.run(
            ["gh", *args], text=True, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, timeout=60, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("GitHub read-only CLI unavailable") from exc
    if result.returncode:
        raise RuntimeError("GitHub read-only metadata or artifact download failed")
    return result.stdout


def api(run_id: int, suffix: str) -> dict:
    value = json.loads(gh("api", f"repos/{REPO}/actions/runs/{run_id}{suffix}"))
    if not isinstance(value, dict):
        raise RuntimeError("Invalid GitHub API response")
    return value


def public_report(path: Path) -> dict:
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 50000:
        raise RuntimeError("Untrusted public artifact")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise RuntimeError("Public artifact is not JSON object")
    return value


def natural(value: object) -> bool:
    return type(value) is int and 0 <= value <= 100000000


def audit(run_id: int) -> dict:
    run = api(run_id, "")
    event = run.get("event")
    head = run.get("head_sha")
    if not (
        run.get("id") == run_id
        and event in ("pull_request", "workflow_dispatch")
        and run.get("status") == "completed"
        and run.get("conclusion") == "success"
        and isinstance(head, str)
        and COMMIT_RE.fullmatch(head)
        and str(run.get("path", "")).split("@", 1)[0] == WORKFLOW
        and isinstance(run.get("head_repository"), dict)
        and run["head_repository"].get("full_name") == REPO
        and (event != "workflow_dispatch" or run.get("head_branch") == "main")
    ):
        raise RuntimeError("Wrong workflow, repository, commit or incomplete run")

    jobs = api(run_id, "/jobs?per_page=100")
    names = {*(f"CPU / {lane}" for lane in LANES), "Aggregate verified CPU evidence"}
    items = jobs.get("jobs")
    if not (
        isinstance(items, list)
        and len(items) == len(names)
        and jobs.get("total_count") == len(names)
        and {item.get("name") for item in items} == names
        and all(
            item.get("status") == "completed" and item.get("conclusion") == "success"
            and item.get("run_id") == run_id
            for item in items
        )
    ):
        raise RuntimeError("Four verified CPU jobs are required")

    evidence = api(run_id, "/artifacts?per_page=100")
    files = evidence.get("artifacts")
    if not isinstance(files, list) or len(files) != len(ARTIFACTS):
        raise RuntimeError("Four unique CPU artifacts required")
    names_seen = [item.get("name") for item in files]
    if set(names_seen) != set(ARTIFACTS.values()) or len(set(names_seen)) != 4:
        raise RuntimeError("Unexpected or duplicate CPU artifacts")
    for item in files:
        if not (
            item.get("expired") is False
            and type(item.get("size_in_bytes")) is int
            and 0 < item["size_in_bytes"] <= 50000
            and isinstance(item.get("workflow_run"), dict)
            and item["workflow_run"].get("id") == run_id
        ):
            raise RuntimeError("Invalid artifact ownership or lifetime")

    with tempfile.TemporaryDirectory(prefix="mini-kuzai-ci-dynamic-") as folder:
        root = Path(folder)
        reports = {}
        for lane, name in ARTIFACTS.items():
            dest = root / lane
            dest.mkdir(mode=0o700)
            gh("run", "download", str(run_id), "-R", REPO, "-n", name, "-D", str(dest))
            reports[lane] = public_report(dest / f"{lane}.json")

    summary = reports["aggregate"]
    revision = summary.get("commit")
    if not isinstance(revision, str) or COMMIT_RE.fullmatch(revision) is None:
        raise RuntimeError("Missing public source revision")

    # PR checkouts may use GitHub's synthetic merge commit. For manual runs,
    # the checked-out revision must equal the run's authenticated head SHA.
    if event == "workflow_dispatch" and revision != head:
        raise RuntimeError("Manual run source commit mismatch")

    total, skipped = 0, 0
    for lane in LANES:
        part = reports[lane]
        if not (
            part.get("schema_version") == 1
            and part.get("lane") == lane
            and part.get("commit") == revision
            and part.get("pass") == 1
            and part.get("failures") == 0
            and part.get("errors") == 0
            and part.get("training_started") == 0
            and part.get("training_authorized") == 0
            and part.get("blind_access") == 0
            and part.get("checkpoint_access") == 0
            and natural(part.get("tests_run"))
            and part["tests_run"] > 0
            and natural(part.get("skipped"))
        ):
            raise RuntimeError("CPU lane mismatch")
        total += part["tests_run"]
        skipped += part["skipped"]

    expected = {
        "CI_CPU_MATRIX_PASS": 1,
        "CI_CPU_LANES": 3,
        "CI_CPU_TESTS_RUN": total,
        "CI_CPU_TESTS_FAILED": 0,
        "CI_CPU_TESTS_ERRORS": 0,
        "CI_CPU_TESTS_SKIPPED": skipped,
        "CI_CPU_TRAINING_STARTED": 0,
        "CI_CPU_TRAINING_AUTHORIZED": 0,
        "CI_CPU_BLIND_ACCESS": 0,
        "CI_CPU_CHECKPOINT_ACCESS": 0,
        "CI_CPU_V84_STARTED": 0,
    }
    if not (
        summary.get("schema_version") == 1
        and summary.get("type") == "PUBLIC_CPU_TESTS_ONLY"
        and summary.get("commit") == revision
        and summary.get("gogit_published") is False
        and summary.get("metrics") == expected
    ):
        raise RuntimeError("CPU matrix summary mismatch")

    result = {
        "SEMANTIC_VALIDATION_COMPLETE": 0,
        "TRAINING_AUTHORIZED": 0,
        "TRAINING_STARTED": 0,
        **expected,
        "CI_CPU_ARTIFACTS_VERIFIED": 4,
        "CI_CPU_JOBS_VERIFIED": 4,
        "CI_CPU_PROVENANCE_PASS": 1,
        "CI_CPU_HEAD_PINNED": 1,
        "CI_CPU_REVISION_CONSISTENT": 1,
        "CI_CPU_RUN_ID": run_id,
    }
    if not (
        len(result) <= 30
        and all(
            (key == "CI_CPU_RUN_ID" and type(value) is int and value > 0)
            or (key != "CI_CPU_RUN_ID" and natural(value))
            for key, value in result.items()
        )
    ):
        raise RuntimeError("Public numeric metric range invalid")
    return result


if __name__ == "__main__":
    try:
        numbers = audit(required_run_id())
    except (RuntimeError, ValueError, TypeError, json.JSONDecodeError):
        print("CI_CPU_DYNAMIC_SAFE_FAILURE=1")
        sys.exit(1)
    print(MARKER)
    for key, value in sorted(numbers.items()):
        print(f"{key}: {value}")
