#!/usr/bin/env python3
"""GOGIT-reviewed, read-only provenance audit for GitHub-hosted CPU matrix PR #18.

Downloads four public Actions JSON artifacts into a temporary directory, checks
their source run, workflow, revision consistency, job status and numeric schema.
Never publishes itself, trains, accesses BLIND or downloads model checkpoints.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = "Kusanagi8200/Mini-Kuzai"
RUN_ID = 49104066006
EXPECTED_HEAD = "6a55af2e7cf9acaf753411cb16938abf123f91cc"
WORKFLOW = ".github/workflows/ci-public-cpu-matrix.yml"
LANES = ("schema", "evidence", "safety")
ARTIFACTS = {**{lane: f"mini-kuzai-cpu-{lane}" for lane in LANES}, "aggregate": "mini-kuzai-cpu-summary"}
MARKER = "##### SECTION RESULTS FOR ASSISTANT ######"


def gh(*args: str) -> str:
    try:
        completed = subprocess.run(
            ["gh", *args], text=True, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, timeout=60, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("GitHub read-only CLI unavailable") from exc
    if completed.returncode:
        raise RuntimeError("GitHub read-only query or artifact download failed")
    return completed.stdout


def api(suffix: str) -> dict:
    result = json.loads(gh("api", f"repos/{REPO}/actions/runs/{RUN_ID}{suffix}"))
    if not isinstance(result, dict):
        raise RuntimeError("GitHub API returned invalid JSON")
    return result


def read_report(path: Path) -> dict:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 50_000:
        raise RuntimeError("Untrusted, missing or excessive public artifact")
    result = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(result, dict):
        raise RuntimeError("Public artifact is not a JSON object")
    return result


def natural(value: object) -> bool:
    return type(value) is int and 0 <= value <= 100_000_000


def audit() -> dict:
    run = api("")
    if not (
        run.get("id") == RUN_ID
        and run.get("event") == "pull_request"
        and run.get("status") == "completed"
        and run.get("conclusion") == "success"
        and run.get("head_sha") == EXPECTED_HEAD
        and str(run.get("path", "")).split("@")[0] == WORKFLOW
        and run.get("head_repository", {}).get("full_name") == REPO
    ):
        raise RuntimeError("Pinned GitHub Actions workflow provenance mismatch")

    jobs = api("/jobs?per_page=100")
    expected_jobs = {*(f"CPU / {lane}" for lane in LANES), "Aggregate verified CPU evidence"}
    successful = [
        item.get("name") for item in jobs.get("jobs", [])
        if item.get("status") == "completed" and item.get("conclusion") == "success"
    ]
    if set(successful) != expected_jobs or len(successful) != len(expected_jobs):
        raise RuntimeError("GitHub Actions CPU jobs are not all successful")

    artifacts = api("/artifacts?per_page=100")
    all_artifacts = artifacts.get("artifacts", [])
    actual = {item.get("name"): item for item in all_artifacts}
    if not set(ARTIFACTS.values()) <= actual.keys():
        raise RuntimeError("Required Actions artifacts missing")
    for name in ARTIFACTS.values():
        item = actual[name]
        if not (
            item.get("expired") is False
            and item.get("size_in_bytes", 0) in range(1, 50_001)
            and item.get("workflow_run", {}).get("id") == RUN_ID
        ):
            raise RuntimeError("Artifact ownership, lifetime or size invalid")

    with tempfile.TemporaryDirectory(prefix="mini-kuzai-ci-audit-") as temp:
        root = Path(temp)
        reports = {}
        for lane, artifact_name in ARTIFACTS.items():
            destination = root / lane
            destination.mkdir(mode=0o700)
            gh(
                "run", "download", str(RUN_ID), "-R", REPO,
                "-n", artifact_name, "-D", str(destination),
            )
            reports[lane] = read_report(destination / f"{lane}.json")

    revision = reports["aggregate"].get("commit")
    if not (
        isinstance(revision, str)
        and len(revision) == 40
        and all(c in "0123456789abcdef" for c in revision)
    ):
        raise RuntimeError("Artifact source revision is invalid")
    # On pull_request runs, checkout may use a synthetic merge SHA rather than
    # the PR head SHA. Require consistency across all four uploaded reports.
    total_tests = 0
    total_skipped = 0
    for lane in LANES:
        item = reports[lane]
        if not (
            item.get("schema_version") == 1
            and item.get("lane") == lane
            and item.get("commit") == revision
            and item.get("pass") == 1
            and item.get("errors") == 0
            and item.get("failures") == 0
            and item.get("training_started") == 0
            and item.get("training_authorized") == 0
            and item.get("blind_access") == 0
            and item.get("checkpoint_access") == 0
            and natural(item.get("tests_run"))
            and item["tests_run"] >= 1
            and natural(item.get("skipped"))
        ):
            raise RuntimeError("Untrusted or failed CPU lane result")
        total_tests += item["tests_run"]
        total_skipped += item["skipped"]

    summary = reports["aggregate"]
    metrics = summary.get("metrics")
    expected = {
        "CI_CPU_MATRIX_PASS": 1,
        "CI_CPU_LANES": 3,
        "CI_CPU_TESTS_RUN": total_tests,
        "CI_CPU_TESTS_FAILED": 0,
        "CI_CPU_TESTS_ERRORS": 0,
        "CI_CPU_TESTS_SKIPPED": total_skipped,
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
        and metrics == expected
    ):
        raise RuntimeError("CPU matrix numeric summary inconsistency")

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
    }
    if len(result) > 30 or any(not natural(v) for v in result.values()):
        raise RuntimeError("GOGIT numeric schema invalid")
    return result


if __name__ == "__main__":
    try:
        metrics = audit()
    except (RuntimeError, ValueError, TypeError, json.JSONDecodeError):
        print("CI_CPU_AUDIT_SAFE_FAILURE=1")
        sys.exit(1)
    print(MARKER)
    for key, value in sorted(metrics.items()):
        print(f"{key}: {value}")
