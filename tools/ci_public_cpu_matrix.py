#!/usr/bin/env python3
"""Public, stdlib-only GitHub Actions CPU matrix runner.

Runs reviewed structural/provenance tests only. No model import, training,
BLIND access, checkpoint access, secrets, network writes or GOGIT push.
Generated JSON is numeric-only evidence for later independent GOGIT review.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANES = {
    "schema": ("test_phase03_reprise_fhc2_integrity_001.py",),
    "evidence": (
        "test_ci_public_evidence_001.py",
        "test_v84_matched_flip_aggregate_001.py",
        "test_v84_scientific_gogit_projection_001.py",
    ),
    "safety": (
        "test_ci_public_safety_001.py",
        "test_v84_runtime_approval_001.py",
        "test_v84_execution_request_001.py",
        "test_v84_approved_readonly_preflight_001.py",
    ),
}
MARKER = "##### SECTION RESULTS FOR ASSISTANT ######"


def commit_sha() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT, capture_output=True, text=True, check=True, timeout=10,
    )
    sha = result.stdout.strip()
    if len(sha) != 40 or any(c not in "0123456789abcdef" for c in sha):
        raise RuntimeError("Invalid git revision")
    return sha


def report_path(path: str) -> Path:
    target = Path(path).resolve()
    if ROOT not in target.parents or target.suffix != ".json":
        raise RuntimeError("Output must be a JSON file inside the checkout")
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def write_json(path: str, content: dict) -> None:
    target = report_path(path)
    if target.is_symlink():
        raise RuntimeError("Refusing symbolic output")
    target.write_text(json.dumps(content, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def run_lane(lane: str, output: str) -> int:
    if lane not in LANES:
        raise RuntimeError("Unreviewed lane")
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for pattern in LANES[lane]:
        suite.addTests(loader.discover(
            start_dir=str(ROOT / "tests"),
            pattern=pattern,
            top_level_dir=str(ROOT / "tests"),
        ))
    stream = io.StringIO()
    results = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    if results.testsRun == 0:
        raise RuntimeError("No tests discovered for the lane")
    source_sha = commit_sha()
    report = {
        "schema_version": 1,
        "lane": lane,
        "commit": source_sha,
        "tests_run": results.testsRun,
        "failures": len(results.failures),
        "errors": len(results.errors),
        "skipped": len(results.skipped),
        "pass": int(results.wasSuccessful()),
        "training_started": 0,
        "training_authorized": 0,
        "blind_access": 0,
        "checkpoint_access": 0,
    }
    write_json(output, report)
    print(stream.getvalue(), end="")
    print(f"CPU_LANE={lane}")
    print(f"CPU_LANE_PASS={report['pass']}")
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream_out:
            stream_out.write(
                f"### CPU lane {lane}\n"
                f"Tests: {results.testsRun}, failures: {len(results.failures)}, "
                f"errors: {len(results.errors)}, pass: {report['pass']}\n"
            )
    return 0 if results.wasSuccessful() else 1


def aggregate(directory: str, output: str) -> int:
    root = Path(directory).resolve()
    expected_sha = commit_sha()
    total = 0
    skipped = 0
    for lane in LANES:
        path = root / (lane + ".json")
        if path.is_symlink() or not path.is_file():
            raise RuntimeError("CPU lane report missing or unsafe")
        data = json.loads(path.read_text(encoding="utf-8"))
        if not (
            isinstance(data, dict)
            and data.get("schema_version") == 1
            and data.get("lane") == lane
            and data.get("commit") == expected_sha
            and data.get("pass") == 1
            and data.get("failures") == 0
            and data.get("errors") == 0
            and data.get("training_started") == 0
            and data.get("training_authorized") == 0
            and data.get("blind_access") == 0
            and data.get("checkpoint_access") == 0
            and type(data.get("tests_run")) is int
            and data["tests_run"] > 0
            and type(data.get("skipped")) is int
            and data["skipped"] >= 0
        ):
            raise RuntimeError("CPU lane evidence or revision mismatch")
        total += data["tests_run"]
        skipped += data["skipped"]
    metrics = {
        "CI_CPU_MATRIX_PASS": 1,
        "CI_CPU_LANES": len(LANES),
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
    aggregate_report = {
        "schema_version": 1,
        "type": "PUBLIC_CPU_TESTS_ONLY",
        "commit": expected_sha,
        "metrics": metrics,
        "gogit_published": False,
    }
    write_json(output, aggregate_report)
    print(MARKER)
    for name, value in sorted(metrics.items()):
        print(f"{name}: {value}")
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream_out:
            stream_out.write(
                f"### CPU matrix PASS\n3 independent lanes, {total} tests, "
                f"{skipped} skipped. No training or BLIND.\n"
                "Evidence artifact only; GOGIT publication requires a separate reviewed step.\n"
            )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    lane = sub.add_parser("run")
    lane.add_argument("--lane", choices=sorted(LANES), required=True)
    lane.add_argument("--output", required=True)
    combined = sub.add_parser("aggregate")
    combined.add_argument("--directory", required=True)
    combined.add_argument("--output", required=True)
    args = parser.parse_args()
    if args.action == "run":
        return run_lane(args.lane, args.output)
    return aggregate(args.directory, args.output)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"CPU_MATRIX_FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
