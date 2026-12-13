#!/usr/bin/env python3
"""FHC2 V84 read-only readiness audit: local SHA-256 + public evidence only.

No Torch, model inference, training, BLIND, checkpoint deserialization or writes.
Only strict public integers are emitted after the GOGIT result marker.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = Path("/root/Mini-Kuzai/runs/v62-margin-001")
HISTORY = ROOT / "reports/assistant-results/history"
MARKER = "##### SECTION RESULTS FOR ASSISTANT ######"
EXPECTED_BLOBS = {
    "phases/MINI-KUZAI-PHASE-03-V84-FROZEN-MATCHED-FLIP-SET-PROTOCOL-002.md":
        "52c6508be57bdc1f940cea04b8494681686705ea",
    "tools/v84_matched_flip_set_control.py":
        "5a76022f66c14d33a04105511a177af30390081d",
    "tools/v84_matched_flip_aggregate.py":
        "cc0cdcf08cc83155fc0367bc0847c95bed923cee",
    "tools/v80_decision_boundary_proximity_control.py":
        "3f395ed8eeaab0caf957323ecd438dc83b5d14dc",
    "tools/v82_post_continuation_context_order_replication.py":
        "1e0d95235d23c0e7c3a56c3ee99257dc81c6f5f8",
    "tools/v83_post_v81_refitted_coordinate_context_order.py":
        "0ee59a66f20aef72536495e47f4d1176ce5ec4a8",
    "automation/dev-flow/receipts/V84-start.json":
        "697f9761a60be07f21999457be9e0b74455304e8",
    "automation/dev-flow/receipts/V83-final.json":
        "e6341ba060418c7c25264db21ce6e131895cd339",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V81-FINAL-CLOSURE-001.json":
        "bc1578008fcb1392e3e7f4ed7812890a7e21a63c",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V82-POST-CONTINUATION-CONTEXT-ORDER-REPLICATION-001.json":
        "77da35e487d2e859a82a931948f8763c040b28af",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V83-POST-V81-REFITTED-COORDINATE-CONTEXT-ORDER-001.json":
        "2094af213be902b537e244e83d63c999712a636b",
}
CI_REPORT = HISTORY / (
    "PHASE03-SMOLTALK-V84-PROTOCOL-FREEZE-CPU-RUN-49106904567-001.json"
)
CHECKPOINTS = {
    "cycle2": RUN / "checkpoint-cycle-02.pt",
    "last": RUN / "checkpoint-last.pt",
    "best": RUN / "checkpoint-best.pt",
}


def run_git(*args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(ROOT), *args],
        text=True, capture_output=True, check=True, timeout=60,
    )
    return result.stdout.strip()


def trusted_file(path: Path) -> Path:
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        raise RuntimeError("V84 preflight source unavailable or unsafe")
    return path


def reviewed_json(path: Path) -> dict:
    p = trusted_file(path)
    if p.stat().st_size > 100_000:
        raise RuntimeError("V84 preflight public JSON larger than expected")
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise RuntimeError("V84 preflight JSON object expected")
    return data


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with trusted_file(path).open("rb") as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(part)
    return digest.hexdigest()


def verify_git() -> None:
    if run_git("branch", "--show-current") != "main":
        raise RuntimeError("V84 preflight requires main")
    if run_git("status", "--porcelain"):
        raise RuntimeError("V84 preflight requires clean worktree")
    # The parent GOGIT wrapper checks remote synchronization independently.
    if run_git("rev-parse", "HEAD") != run_git("rev-parse", "origin/main"):
        raise RuntimeError("V84 preflight requires synchronized main")
    for relative, expected in EXPECTED_BLOBS.items():
        path = trusted_file(ROOT / relative)
        run_git("ls-files", "--error-unmatch", "--", relative)
        if run_git("hash-object", "--", str(path)) != expected:
            raise RuntimeError("V84 preflight immutable Git blob mismatch")


def verify_reports() -> None:
    v81 = reviewed_json(
        HISTORY / "PHASE03-SMOLTALK-V81-FINAL-CLOSURE-001.json"
    )
    v82 = reviewed_json(
        HISTORY / "PHASE03-SMOLTALK-V82-POST-CONTINUATION-CONTEXT-ORDER-REPLICATION-001.json"
    )
    v83 = reviewed_json(
        HISTORY / "PHASE03-SMOLTALK-V83-POST-V81-REFITTED-COORDINATE-CONTEXT-ORDER-001.json"
    )
    ci = reviewed_json(CI_REPORT)
    s = reviewed_json(ROOT / "automation/dev-flow/receipts/V84-start.json")
    f = reviewed_json(ROOT / "automation/dev-flow/receipts/V83-final.json")

    if not (
        v81.get("step_id") == "PHASE03-SMOLTALK-V81-FINAL-CLOSURE-001"
        and v81.get("training_authorized") is False
        and v81.get("metrics", {}).get("V81_FINAL_WINDOW_CLOSED") == 1
        and v81["metrics"].get("V81_FINAL_FURTHER_TRAINING_AUTHORIZED") == 0
        and v81["metrics"].get("V81_FINAL_STEPS") == 136
        and v81["metrics"].get("V81_FINAL_EXPOSURE") == 1181302
        and v82.get("step_id")
        == "PHASE03-SMOLTALK-V82-POST-CONTINUATION-CONTEXT-ORDER-REPLICATION-001"
        and v82.get("training_authorized") is False
        and v82.get("metrics", {}).get("V82_PASS") == 1
        and v82["metrics"].get("V82_FINAL_PRED_CHANGED") == 38
        and v82["metrics"].get("V82_FINAL_SIGN_CHANGED") == 38
        and v82["metrics"].get("V82_BLIND_ACCESS") == 0
        and v83.get("step_id")
        == "PHASE03-SMOLTALK-V83-POST-V81-REFITTED-COORDINATE-CONTEXT-ORDER-001"
        and v83.get("training_authorized") is False
        and v83.get("metrics", {}).get("V83_PASS") == 1
        and v83["metrics"].get("V83_OLD_PRED_CHANGED") == 38
        and v83["metrics"].get("V83_REFIT_PRED_CHANGED") == 34
        and v83["metrics"].get("V83_REFIT_SIGN_CHANGED") == 34
        and v83["metrics"].get("V83_BLIND_ACCESS") == 0
        and ci.get("step_id")
        == "PHASE03-SMOLTALK-V84-PROTOCOL-FREEZE-CPU-RUN-49106904567-001"
        and ci.get("metrics", {}).get("CI_CPU_MATRIX_PASS") == 1
        and ci["metrics"].get("CI_CPU_PROVENANCE_PASS") == 1
        and ci["metrics"].get("CI_CPU_TRAINING_STARTED") == 0
        and ci["metrics"].get("CI_CPU_BLIND_ACCESS") == 0
        and s.get("step") == "V84"
        and s.get("status") == "PUBLISHED"
        and s.get("command") == "START-DEV-FLOW"
        and s.get("github_url")
        == "https://github.com/Kusanagi8200/Mini-Kuzai/discussions/22"
        and f.get("step") == "V83"
        and f.get("status") == "PUBLISHED"
    ):
        raise RuntimeError("V84 preflight published source evidence invalid")


def verify_runtime() -> None:
    if RUN.is_symlink() or not RUN.is_dir():
        raise RuntimeError("V84 preflight checkpoint directory invalid")
    if (RUN / ".training.lock").exists() or (RUN / ".training.lock").is_symlink():
        raise RuntimeError("V84 preflight blocked by training lock")
    for relative in (
        "automation/science/authorizations/V84-execute.json",
        "automation/dev-flow/requests/V84-final.json",
        "automation/dev-flow/receipts/V84-final.json",
    ):
        path = ROOT / relative
        if path.exists() or path.is_symlink():
            raise RuntimeError("V84 execution authorization or FINAL already present")
    if (RUN / "checkpoint-cycle-04.pt").exists():
        raise RuntimeError("V84 preflight unexpected cycle 4 checkpoint")
    for name in ("RUN-MANIFEST.json", "RUN-SUMMARY.json"):
        obj = reviewed_json(RUN / name)
        if not (
            obj.get("status") == "STOPPED"
            and obj.get("stop_reason") == "MAX_EXPOSURE_TOKENS"
            and obj.get("optimizer_steps") == 136
            and obj.get("exposure_tokens") == 1181302
        ):
            raise RuntimeError("V84 local frozen run manifest mismatch")


def main() -> None:
    verify_git()
    verify_reports()
    verify_runtime()
    before = {name: sha256(path) for name, path in CHECKPOINTS.items()}
    if len(set(before.values())) != 3:
        raise RuntimeError("V84 checkpoint fingerprints unexpectedly identical")
    after = {name: sha256(path) for name, path in CHECKPOINTS.items()}
    if before != after:
        raise RuntimeError("V84 checkpoint changed during preflight")

    metrics = {
        "SEMANTIC_VALIDATION_COMPLETE": 0,
        "TRAINING_AUTHORIZED": 0,
        "TRAINING_STARTED": 0,
        "V84_PREFLIGHT_PASS": 1,
        "V84_PREFLIGHT_CPU_ONLY": 1,
        "V84_PREFLIGHT_START_RECEIPT": 1,
        "V84_PREFLIGHT_V83_FINAL": 1,
        "V84_PREFLIGHT_V82_REPORT": 1,
        "V84_PREFLIGHT_V83_REPORT": 1,
        "V84_PREFLIGHT_PROTOCOL_PIN": 1,
        "V84_PREFLIGHT_SOURCES_PIN": len(EXPECTED_BLOBS),
        "V84_PREFLIGHT_CHECKPOINTS": len(CHECKPOINTS),
        "V84_PREFLIGHT_CHECKPOINT_HASHES": len(CHECKPOINTS),
        "V84_PREFLIGHT_HASH_STABLE": 1,
        "V84_PREFLIGHT_HISTORIC_SHA_PIN": 0,
        "V84_PREFLIGHT_TRAIN_LOCK": 0,
        "V84_PREFLIGHT_EXEC_PERMIT": 0,
        "V84_PREFLIGHT_FINAL_REQUEST": 0,
        "V84_PREFLIGHT_BLIND_ACCESS": 0,
        "V84_PREFLIGHT_SCIENTIFIC_EXECUTION": 0,
    }
    if not (
        len(metrics) <= 30
        and all(type(value) is int and 0 <= value <= 100000000
                for value in metrics.values())
    ):
        raise RuntimeError("V84 public metrics schema rejected")

    print(MARKER)
    for key, value in sorted(metrics.items()):
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
