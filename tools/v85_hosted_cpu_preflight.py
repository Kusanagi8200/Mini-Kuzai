#!/usr/bin/env python3
"""Engineering-only hosted CPU preflight. Synthetic integer data; no model inputs."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import resource
import shutil
import sys
import time
from pathlib import Path

STEP = "V85-HOSTED-CPU-PREFLIGHT-001"
LANES = 4
ROWS = 4096
BINS = 16
SCHEMA = 1
SEED = "mini-kuzai-synthetic-cpu-v1"


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    require(not path.exists(), "Refusing to overwrite evidence")
    path.write_bytes(canonical(value))


def read_json(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 65536, "Unsafe evidence file")
    raw = path.read_bytes()
    value = json.loads(raw)
    require(isinstance(value, dict) and canonical(value) == raw, "Noncanonical evidence")
    return value


def identity():
    sha = os.environ["GITHUB_SHA"]
    require(len(sha) == 40 and all(c in "0123456789abcdef" for c in sha), "Invalid source SHA")
    require(os.environ["GITHUB_ACTIONS"] == "true" and os.environ["RUNNER_ENVIRONMENT"] == "github-hosted",
            "Hosted runner required")
    require(os.environ["RUNNER_OS"] == "Linux", "Linux runner required")
    return {
        "source_commit": sha,
        "run_id": int(os.environ["GITHUB_RUN_ID"]),
        "run_attempt": int(os.environ["GITHUB_RUN_ATTEMPT"]),
        "source_sha256": digest(Path(__file__).read_bytes()),
        "python_version": platform.python_version(),
        "machine": platform.machine(),
    }


def resources():
    fields = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key, value = line.split(":", 1)
        if key in ("MemTotal", "MemAvailable"):
            fields[key] = int(value.split()[0])
    return {
        "cpu_count": os.cpu_count(),
        "cpu_affinity": len(os.sched_getaffinity(0)),
        "memory_total_kib": fields["MemTotal"],
        "memory_available_kib": fields["MemAvailable"],
        "disk_free_bytes": shutil.disk_usage(os.environ["RUNNER_TEMP"]).free,
    }


def bounds(lane):
    require(type(lane) is int and 0 <= lane < LANES, "Unexpected lane")
    return lane * ROWS, (lane + 1) * ROWS


def value_at(index):
    raw = hashlib.sha256(f"{SEED}:{index}".encode("ascii")).digest()
    return int.from_bytes(raw[:4], "big") % 1000003


def compute(lane):
    start, stop = bounds(lane)
    total = squares = 0
    histogram = [0] * BINS
    h = hashlib.sha256()
    for index in range(start, stop):
        value = value_at(index)
        total += value
        squares += value * value
        histogram[value % BINS] += 1
        h.update(f"{index}:{value}\n".encode("ascii"))
    return {"lane": lane, "start": start, "stop": stop, "count": stop - start,
            "sum": total, "sum_squares": squares, "histogram": histogram,
            "ordered_rows_sha256": h.hexdigest()}


def reference(lane):
    start, stop = bounds(lane)
    pairs = [(i, value_at(i)) for i in range(start, stop)]
    values = [v for _, v in pairs]
    return {"lane": lane, "start": start, "stop": stop, "count": len(values),
            "sum": sum(values), "sum_squares": sum(v ** 2 for v in values),
            "histogram": [sum(v % BINS == b for v in values) for b in range(BINS)],
            "ordered_rows_sha256": digest("".join(f"{i}:{v}\n" for i, v in pairs).encode("ascii"))}


def prepare(args):
    started = time.monotonic_ns()
    shard = compute(args.lane)
    data = {"schema_version": SCHEMA, "seed": SEED, "identity": identity(), "shard": shard}
    write_json(args.cache / "shard.json", data)
    write_json(args.proof, {"cache_sha256": digest(canonical(data)), "resources": resources(),
                           "prepare_ms": (time.monotonic_ns() - started) // 1000000})


def verify(args):
    started = time.monotonic_ns()
    require(os.environ.get("CACHE_HIT") == "true", "Exact hosted cache restore required")
    proof = read_json(args.proof)
    data = read_json(args.cache / "shard.json")
    require(data == {"schema_version": SCHEMA, "seed": SEED, "identity": identity(),
                     "shard": reference(args.lane)}, "Cache content or independent reference mismatch")
    require(digest(canonical(data)) == proof["cache_sha256"], "Cache SHA256 mismatch")
    require(compute(args.lane) == data["shard"], "Repeated calculation mismatch")
    report = {"schema_version": SCHEMA, "step_id": STEP, "identity": identity(),
              "shard": data["shard"], "cache_sha256": proof["cache_sha256"],
              "cache_restore_pass": 1, "reference_pass": 1, "repeat_pass": 1,
              "resources": proof["resources"], "prepare_ms": proof["prepare_ms"],
              "verify_ms": (time.monotonic_ns() - started) // 1000000,
              "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "training_started": 0, "blind_access": 0, "scientific_execution": 0}
    write_json(args.output, report)
    print(f"LANE={args.lane} CACHE_RESTORE=PASS REFERENCE=PASS REPEAT=PASS")


def aggregate(args):
    started = time.monotonic_ns()
    ident = identity()
    reports = []
    hashes = []
    require({p.name for p in args.directory.iterdir()} == {f"lane-{n}.json" for n in range(LANES)},
            "Unexpected or missing lane artifacts")
    for lane in range(LANES):
        path = args.directory / f"lane-{lane}.json"
        report = read_json(path)
        require(report["schema_version"] == SCHEMA and report["step_id"] == STEP
                and report["identity"] == ident, "Evidence revision or environment mismatch")
        require(report["shard"] == reference(lane), "Independent aggregate reference mismatch")
        require(report["cache_sha256"] == digest(canonical({"schema_version": SCHEMA, "seed": SEED,
                "identity": ident, "shard": report["shard"]})), "Lane cache digest mismatch")
        require(all(type(report[k]) is int and report[k] == 1 for k in
                    ("cache_restore_pass", "reference_pass", "repeat_pass")), "Lane verification failed")
        require(all(type(report[k]) is int and report[k] == 0 for k in
                    ("training_started", "blind_access", "scientific_execution")), "Safety boundary failed")
        r = report["resources"]
        require(all(type(r[k]) is int and r[k] > 0 for k in
                    ("cpu_count", "cpu_affinity", "memory_total_kib", "memory_available_kib", "disk_free_bytes")),
                "Missing runner resources")
        require(all(type(report[k]) is int and report[k] >= 0 for k in
                    ("prepare_ms", "verify_ms", "peak_rss_kib")), "Invalid resource measurements")
        reports.append(report)
        hashes.append(digest(path.read_bytes()))
    shards = [r["shard"] for r in reports]
    values = [value_at(i) for i in range(LANES * ROWS)]
    merged = {"count": sum(s["count"] for s in shards),
              "sum": sum(s["sum"] for s in shards),
              "sum_squares": sum(s["sum_squares"] for s in shards),
              "histogram": [sum(s["histogram"][b] for s in shards) for b in range(BINS)]}
    require(merged == {"count": len(values), "sum": sum(values),
                       "sum_squares": sum(v ** 2 for v in values),
                       "histogram": [sum(v % BINS == b for v in values) for b in range(BINS)]},
            "Merged synthetic workload differs from serial reference")
    summary = {"schema_version": SCHEMA, "step_id": STEP, "identity": ident,
               "status": "ENGINEERING_PREFLIGHT_ONLY", "lane_sha256": hashes,
               "lanes": [{"lane": r["shard"]["lane"], "resources": r["resources"],
                          "prepare_ms": r["prepare_ms"], "verify_ms": r["verify_ms"],
                          "peak_rss_kib": r["peak_rss_kib"], "cache_sha256": r["cache_sha256"]}
                         for r in reports],
               "aggregate": merged,
               "aggregate_ms": (time.monotonic_ns() - started) // 1000000,
               "metrics": {"V85_HOSTED_CPU_PREFLIGHT_PASS": 1, "V85_HOSTED_CPU_LANES": LANES,
                           "V85_HOSTED_CPU_SYNTHETIC_ROWS": merged["count"],
                           "V85_HOSTED_CPU_CACHE_RESTORES": LANES,
                           "V85_HOSTED_CPU_REFERENCE_PASSES": LANES,
                           "V85_HOSTED_CPU_REPEAT_PASSES": LANES,
                           "V85_HOSTED_CPU_AGGREGATE_PASS": 1, "V85_STARTED": 0,
                           "TRAINING_AUTHORIZED": 0, "TRAINING_STARTED": 0,
                           "V85_BLIND_ACCESS": 0, "SCIENTIFIC_EXECUTION": 0},
               "next_action": "REVIEW_DATA_RELEASE_AND_V85_PROTOCOL"}
    write_json(args.output, summary)
    args.output.with_suffix(".json.sha256").write_text(
        digest(args.output.read_bytes()) + "  " + args.output.name + "\n", encoding="ascii")
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    print("STEP_ID=" + STEP)
    for k, v in summary["metrics"].items():
        print(f"{k}={v}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "verify"):
        p = commands.add_parser(name)
        p.add_argument("--lane", type=int, required=True)
        p.add_argument("--cache", type=Path, required=True)
        p.add_argument("--proof", type=Path, required=True)
        if name == "verify":
            p.add_argument("--output", type=Path, required=True)
    p = commands.add_parser("aggregate")
    p.add_argument("--directory", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    globals()[args.command](args)


if __name__ == "__main__":
    main()
