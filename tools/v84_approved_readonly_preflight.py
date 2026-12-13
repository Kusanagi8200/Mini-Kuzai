#!/usr/bin/env python3
"""Approved V84 FHC2 pre-execution verification; standard-library only.

This script does not import Torch, deserialize checkpoints, run inference,
mutate model weights, access BLIND, or publish any evidence. It reads frozen
public reports, local manifests and checkpoint SHA-256 hashes.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEGACY = ROOT / "tools/public-audits/phase03_v84_cpu_readiness_001.py"
RUN = Path("/root/Mini-Kuzai/runs/v62-margin-001")
CHECKPOINTS = {
    "cycle2": RUN / "checkpoint-cycle-02.pt",
    "last": RUN / "checkpoint-last.pt",
    "best": RUN / "checkpoint-best.pt",
}
PINS = {
    "phases/MINI-KUZAI-PHASE-03-V84-FROZEN-MATCHED-FLIP-SET-PROTOCOL-002.md":
        "52c6508be57bdc1f940cea04b8494681686705ea",
    "tools/v84_matched_flip_set_control.py":
        "caffaad634076f2a9868fe388f745969e0099a1c",
    "tools/v84_permit_transition_contract.py":
        "d5cfb4a97b9bb031e2e1e441ff0a02b339f5acfd",
    "tools/public-audits/phase03_v84_scientific_aggregate_001.py":
        "661b891869c9d66ff75d4651c75ed80461e2817c",
    "tools/v84_matched_flip_aggregate.py":
        "cc0cdcf08cc83155fc0367bc0847c95bed923cee",
}
MARKER = "##### SECTION RESULTS FOR ASSISTANT ######"


def git(*args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(ROOT), *args],
        check=True, capture_output=True, text=True, timeout=60,
    )
    return result.stdout.strip()


def load_legacy():
    if LEGACY.is_symlink() or not LEGACY.is_file():
        raise RuntimeError("V84 historical readiness source missing or symlinked")
    spec = importlib.util.spec_from_file_location("v84_archived_readiness", LEGACY)
    if spec is None or spec.loader is None:
        raise RuntimeError("V84 historical readiness source unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def local_sha256(path: Path) -> str:
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        raise RuntimeError("V84 checkpoint missing, empty, or symlinked")
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()


def main() -> None:
    if git("branch", "--show-current") != "main":
        raise RuntimeError("V84 must run from main")
    if git("status", "--porcelain"):
        raise RuntimeError("V84 requires a clean checkout")
    git("fetch", "--no-tags", "origin", "main")
    if git("rev-parse", "HEAD") != git("rev-parse", "origin/main"):
        raise RuntimeError("V84 requires synchronized main")
    if git("status", "--porcelain"):
        raise RuntimeError("V84 repository changed during remote verification")

    legacy = load_legacy()
    for rel, expected in legacy.EXPECTED_BLOBS.items():
        # The archived readiness document is frozen and pins the PRE-hardening
        # controller. Do not reinterpret its old result as current approval.
        if rel == "tools/v84_matched_flip_set_control.py":
            continue
        PINS.setdefault(rel, expected)

    for rel, expected in PINS.items():
        path = ROOT / rel
        if path.is_symlink() or not path.is_file():
            raise RuntimeError("V84 pinned dependency missing or symlinked")
        git("ls-files", "--error-unmatch", "--", rel)
        if git("hash-object", "--", str(path)) != expected:
            raise RuntimeError("V84 source pin mismatch")
        if git("rev-parse", f"HEAD:{rel}") != expected:
            raise RuntimeError("V84 source uncommitted or mismatched")

    sys.path.insert(0, str(ROOT / "tools"))
    from v84_permit_transition_contract import inspect

    if inspect(ROOT) != "APPROVED_REVIEWED":
        raise RuntimeError("V84 separately committed execution approval missing")
    legacy.verify_reports()

    if RUN.is_symlink() or not RUN.is_dir():
        raise RuntimeError("V84 frozen checkpoint directory invalid")
    if (RUN / ".training.lock").exists() or (RUN / ".training.lock").is_symlink():
        raise RuntimeError("V84 active training lock present")
    if (RUN / "checkpoint-cycle-04.pt").exists():
        raise RuntimeError("V84 unexpected cycle-4 checkpoint")
    for rel in (
        "automation/dev-flow/requests/V84-final.json",
        "automation/dev-flow/receipts/V84-final.json",
    ):
        path = ROOT / rel
        if path.exists() or path.is_symlink():
            raise RuntimeError("V84 FINAL flow already present")

    for name in ("RUN-MANIFEST.json", "RUN-SUMMARY.json"):
        data = legacy.reviewed_json(RUN / name)
        if not (
            data.get("status") == "STOPPED"
            and data.get("stop_reason") == "MAX_EXPOSURE_TOKENS"
            and data.get("optimizer_steps") == 136
            and data.get("exposure_tokens") == 1181302
        ):
            raise RuntimeError("V84 frozen run manifest mismatch")

    first = {name: local_sha256(p) for name, p in CHECKPOINTS.items()}
    if len(set(first.values())) != 3:
        raise RuntimeError("V84 distinct checkpoint identity check failed")
    second = {name: local_sha256(p) for name, p in CHECKPOINTS.items()}
    if second != first:
        raise RuntimeError("V84 checkpoint SHA-256 not stable during preflight")
    if git("status", "--porcelain"):
        raise RuntimeError("V84 preflight changed tracked or untracked files")

    # Checkpoint hashes are deliberately NOT printed or published.
    # The frozen science controller recomputes all three hashes after its
    # replay and two independently counted matched passes.
    print(MARKER)
    for key, value in (
        ("V84_CURRENT_PREFLIGHT_PASS", 1),
        ("V84_APPROVAL_PAIR_VALID", 1),
        ("V84_CURRENT_SOURCE_PINS", len(PINS)),
        ("V84_CHECKPOINT_SHA256_STABLE", 1),
        ("V84_FROZEN_REPORTS_VALID", 1),
        ("V84_TRAINING_STARTED", 0),
        ("V84_BLIND_ACCESS", 0),
        ("V84_SCIENTIFIC_EXECUTION_STARTED", 0),
    ):
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
