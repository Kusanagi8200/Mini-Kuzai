#!/usr/bin/env python3
"""Read-only FHC2 recovery gate. Publishes numeric aggregates through GOGIT only.

No training, BLIND access, checkpoint writes or scientific V84 work.
SHA-256 stability is checked within this run; historical anchoring is NOT claimed.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[2]
RUN = Path("/root/Mini-Kuzai/runs/v62-margin-001")
HISTORY = ROOT / "reports/assistant-results/history"
V83 = HISTORY / "PHASE03-SMOLTALK-V83-POST-V81-REFITTED-COORDINATE-CONTEXT-ORDER-001.json"
V83_FINAL = ROOT / "automation/dev-flow/receipts/V83-final.json"
MARKER = "##### SECTION RESULTS FOR ASSISTANT ######"


def verified_file(path: Path) -> Path:
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        raise RuntimeError("Required input missing or unsafe")
    return path


def read_json(path: Path) -> dict:
    data = json.loads(verified_file(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise RuntimeError("Invalid reviewed JSON")
    return data


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with verified_file(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def checkpoint_metadata(path: Path, steps: int, tokens: int) -> None:
    # Local checkpoint produced by the project's frozen, reviewed trainer.
    # Never use on untrusted or externally supplied checkpoint files.
    data = torch.load(verified_file(path), map_location="cpu", weights_only=False)
    if not (
        isinstance(data, dict)
        and data.get("schema_version") == "v62-margin-checkpoint-1"
        and data.get("step") == steps
        and data.get("exposure_tokens") == tokens
        and isinstance(data.get("model"), dict)
    ):
        raise RuntimeError("Checkpoint metadata mismatch")


def main() -> None:
    if RUN.is_symlink() or not RUN.is_dir():
        raise RuntimeError("Unsafe checkpoint directory")
    if (RUN / ".training.lock").exists() or (RUN / ".training.lock").is_symlink():
        raise RuntimeError("Training lock present")

    paths = {
        "cycle2": verified_file(RUN / "checkpoint-cycle-02.pt"),
        "last": verified_file(RUN / "checkpoint-last.pt"),
        "best": verified_file(RUN / "checkpoint-best.pt"),
    }
    if (RUN / "checkpoint-cycle-04.pt").exists() or (RUN / "checkpoint-cycle-04.pt").is_symlink():
        raise RuntimeError("Unexpected cycle-4 checkpoint")

    before = {name: sha256(path) for name, path in paths.items()}
    if len(set(before.values())) != 3:
        raise RuntimeError("Checkpoints unexpectedly identical")

    checkpoint_metadata(paths["cycle2"], 69, 597982)
    checkpoint_metadata(paths["last"], 136, 1181302)
    best = torch.load(paths["best"], map_location="cpu", weights_only=False)
    if not isinstance(best, dict) or best.get("schema_version") != "v62-margin-checkpoint-1":
        raise RuntimeError("Best checkpoint metadata mismatch")

    for name in ("RUN-SUMMARY.json", "RUN-MANIFEST.json"):
        report = read_json(RUN / name)
        if not (
            report.get("status") == "STOPPED"
            and report.get("stop_reason") == "MAX_EXPOSURE_TOKENS"
            and report.get("optimizer_steps") == 136
            and report.get("exposure_tokens") == 1181302
        ):
            raise RuntimeError("Frozen V81 run metadata mismatch")

    report = read_json(V83)
    m = report.get("metrics", {})
    if not (
        report.get("step_id") == "PHASE03-SMOLTALK-V83-POST-V81-REFITTED-COORDINATE-CONTEXT-ORDER-001"
        and report.get("status") == "PUBLIC_AGGREGATE_REVIEW_ONLY"
        and report.get("training_authorized") is False
        and m.get("V83_PASS") == 1
        and m.get("V83_BLIND_ACCESS") == 0
        and m.get("TRAINING_STARTED") == 0
        and m.get("V83_REFIT_PRED_CHANGED") == 34
    ):
        raise RuntimeError("V83 frozen scientific evidence mismatch")

    final = read_json(V83_FINAL)
    if not (final.get("step") == "V83" and final.get("status") == "PUBLISHED"):
        raise RuntimeError("V83 final receipt mismatch")
    for rel in (
        "automation/dev-flow/requests/V84-start.json",
        "automation/dev-flow/receipts/V84-start.json",
        "automation/dev-flow/requests/V84-final.json",
        "automation/dev-flow/receipts/V84-final.json",
    ):
        path = ROOT / rel
        if path.exists() or path.is_symlink():
            raise RuntimeError("V84 publication boundary changed")

    if not torch.cuda.is_available() or torch.version.cuda is None:
        raise RuntimeError("CUDA runtime unavailable")
    if not torch.cuda.is_bf16_supported():
        raise RuntimeError("BF16 unsupported")
    count = torch.cuda.device_count()
    memory_mib = torch.cuda.get_device_properties(0).total_memory // (1024 * 1024)
    if count < 1 or memory_mib < 1:
        raise RuntimeError("GPU inventory invalid")
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"],
            capture_output=True, text=True, check=False, timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("NVIDIA inventory unavailable") from exc
    if result.returncode or not result.stdout.strip():
        raise RuntimeError("NVIDIA inventory failed")

    after = {name: sha256(path) for name, path in paths.items()}
    if before != after:
        raise RuntimeError("Checkpoint changed during read-only audit")

    metrics = {
        "SEMANTIC_VALIDATION_COMPLETE": 0,
        "TRAINING_AUTHORIZED": 0,
        "TRAINING_STARTED": 0,
        "REPRISE_PASS": 1,
        "REPRISE_CHECKPOINT_FILES": 3,
        "REPRISE_CHECKPOINT_METADATA": 3,
        "REPRISE_HASHES_COMPUTED": 3,
        "REPRISE_HASHES_STABLE": 1,
        "REPRISE_SHA256_PINNED": 0,
        "REPRISE_CHECKPOINT_DISTINCT": 1,
        "REPRISE_TRAINING_LOCK": 0,
        "REPRISE_MANIFEST": 1,
        "REPRISE_SUMMARY": 1,
        "REPRISE_V83_REPORT": 1,
        "REPRISE_V83_FINAL_RECEIPT": 1,
        "REPRISE_V84_NOT_STARTED": 1,
        "REPRISE_GPU_AVAILABLE": 1,
        "REPRISE_CUDA_BF16": 1,
        "REPRISE_NVIDIA_SMI": 1,
        "REPRISE_GPU_MEMORY_MIB": int(memory_mib),
        "REPRISE_GPU_COUNT": count,
        "REPRISE_BLIND_ACCESS": 0,
    }
    if len(metrics) > 30 or any(type(value) is not int or value < 0 for value in metrics.values()):
        raise RuntimeError("Public metric schema invalid")
    print(MARKER)
    for key, value in sorted(metrics.items()):
        print(f"{key}: {value}")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("REPRISE_SAFE_FAILURE=1")
        sys.exit(1)
