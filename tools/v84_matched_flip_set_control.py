#!/usr/bin/env python3
"""V84 matched-flip control, NOT executable without a separate committed permit.

Scientific inference is read-only. This module does not train, mutate model
weights, access BLIND or publish token-level or position-level outputs.
GitHub Actions may static-test this source but never imports/runs torch.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = Path("/root/Mini-Kuzai/runs/v62-margin-001")
CYCLE2 = RUN / "checkpoint-cycle-02.pt"
FINAL = RUN / "checkpoint-last.pt"
BEST = RUN / "checkpoint-best.pt"
PROTOCOL = ROOT / "phases/MINI-KUZAI-PHASE-03-V84-FROZEN-MATCHED-FLIP-SET-PROTOCOL-002.md"
PERMIT = ROOT / "automation/science/authorizations/V84-execute.json"
V83_SOURCE = ROOT / "tools/v83_post_v81_refitted_coordinate_context_order.py"
SOURCE = ROOT / "tools/v84_matched_flip_set_control.py"
V83_REPORT = ROOT / "reports/assistant-results/history/PHASE03-SMOLTALK-V83-POST-V81-REFITTED-COORDINATE-CONTEXT-ORDER-001.json"
V82_REPORT = ROOT / "reports/assistant-results/history/PHASE03-SMOLTALK-V82-POST-CONTINUATION-CONTEXT-ORDER-REPLICATION-001.json"
START_RECEIPT = ROOT / "automation/dev-flow/receipts/V84-start.json"
PROTOCOL_BLOB = "52c6508be57bdc1f940cea04b8494681686705ea"
PINNED = {
    V83_SOURCE: "0ee59a66f20aef72536495e47f4d1176ce5ec4a8",
    ROOT / "tools/v82_post_continuation_context_order_replication.py":
        "1e0d95235d23c0e7c3a56c3ee99257dc81c6f5f8",
    ROOT / "tools/v80_decision_boundary_proximity_control.py":
        "3f395ed8eeaab0caf957323ecd438dc83b5d14dc",
    V83_REPORT: "2094af213be902b537e244e83d63c999712a636b",
    V82_REPORT: "77da35e487d2e859a82a931948f8763c040b28af",
    START_RECEIPT: "697f9761a60be07f21999457be9e0b74455304e8",
}


def git(*args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(ROOT), *args],
        check=True, text=True, capture_output=True, timeout=60,
    )
    return result.stdout.strip()


def blob(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise RuntimeError("V84 source missing or symlinked")
    return git("hash-object", "--", str(path))


def read_json(path: Path) -> dict:
    if path.is_symlink() or not path.is_file():
        raise RuntimeError("V84 JSON dependency unavailable")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise RuntimeError("V84 JSON object expected")
    return data


def file_sha256(path: Path) -> str:
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        raise RuntimeError("V84 checkpoint unavailable or unsafe")
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def fingerprints() -> dict[str, str]:
    return {k: file_sha256(p) for k, p in (
        ("cycle2", CYCLE2), ("final", FINAL), ("best", BEST),
    )}


def verify_execution_gate() -> None:
    # No permit is shipped with this implementation; user approval and
    # a reviewed, separately committed authorization are mandatory.
    if not PERMIT.is_file() or PERMIT.is_symlink():
        raise RuntimeError("V84 SCIENTIFIC EXECUTION BLOCKED: no approved permit")
    if git("branch", "--show-current") != "main" or git("status", "--porcelain"):
        raise RuntimeError("V84 execution requires clean main")
    git("fetch", "--no-tags", "origin", "main")
    if git("rev-parse", "HEAD") != git("rev-parse", "origin/main"):
        raise RuntimeError("V84 local and remote main differ")
    relative = PERMIT.relative_to(ROOT).as_posix()
    if git("show", f"HEAD:{relative}") != PERMIT.read_text(encoding="utf-8").strip():
        raise RuntimeError("V84 permit not identical to committed main")
    permit = read_json(PERMIT)
    expected = {
        "schema_version": 1,
        "command": "AUTHORIZE-V84-READONLY-EXECUTION",
        "step": "V84",
        "status": "APPROVED",
        "scope": "READ_ONLY_FINAL_CHECKPOINT_VALIDATION",
        "protocol_blob": PROTOCOL_BLOB,
        "source_blob": blob(SOURCE),
    }
    if permit != expected:
        raise RuntimeError("V84 execution permit failed exact validation")

    # A valid permit file alone is not operator authorization.
    # The independent committed approval receipt is mandatory at runtime,
    # not just for GitHub Actions static checks. This check reads only Git
    # metadata and public JSON, before any checkpoint/model access.
    from v84_permit_transition_contract import inspect as inspect_approval
    if inspect_approval(ROOT) != "APPROVED_REVIEWED":
        raise RuntimeError("V84 separately reviewed operator approval missing")

    if blob(PROTOCOL) != PROTOCOL_BLOB:
        raise RuntimeError("V84 protocol fingerprint mismatch")
    for path, expected_blob in PINNED.items():
        if blob(path) != expected_blob:
            raise RuntimeError("V84 immutable source fingerprint mismatch")
    report = read_json(V83_REPORT)
    metrics = report.get("metrics", {})
    if not (
        report.get("step_id")
        == "PHASE03-SMOLTALK-V83-POST-V81-REFITTED-COORDINATE-CONTEXT-ORDER-001"
        and report.get("training_authorized") is False
        and report.get("semantic_validation_complete") is False
        and report.get("private_conversation_data_included") is False
        and metrics.get("V83_PASS") == 1
        and metrics.get("V83_REFIT_PRED_CHANGED") == 34
        and metrics.get("V83_REFIT_SIGN_CHANGED") == 34
        and metrics.get("V83_BLIND_ACCESS") == 0
        and metrics.get("TRAINING_STARTED") == 0
    ):
        raise RuntimeError("V84 published V83 scientific baseline failed")
    receipt = read_json(START_RECEIPT)
    if not (
        receipt.get("status") == "PUBLISHED"
        and receipt.get("step") == "V84"
        and receipt.get("command") == "START-DEV-FLOW"
        and receipt.get("github_url")
        == "https://github.com/Kusanagi8200/Mini-Kuzai/discussions/22"
    ):
        raise RuntimeError("V84 official START receipt invalid")
    if RUN.is_symlink() or not RUN.is_dir() or (RUN / ".training.lock").exists():
        raise RuntimeError("V84 runtime missing, unsafe or training-locked")


def imported(name: str, path: Path):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError("V84 scientific dependency import unavailable")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def matched_pass(V83, baseline: dict) -> dict[str, int]:
    import sys
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import torch
    from mini_kuzai import phase03_v62_trainer as T
    from v84_matched_flip_aggregate import (
        empty_counts, update_counts, finalize_counts,
    )

    torch.set_grad_enabled(False)
    V82 = imported("v84_v82", V83.V82_SOURCE)
    V80 = V82.imported("v84_v80", V82.V80_SOURCE)
    V79, V77, model, device, validation, old_mean, old_pc1, old_residual, unigram = (
        V82.prepare_frozen_coordinate(V80)
    )
    if device.type != "cuda" or not torch.cuda.is_bf16_supported():
        raise RuntimeError("V84 requires frozen CUDA BF16 inference path")
    runtime = T.verify_runtime(
        ROOT / "mini_kuzai/phase03_v62_trainer.py",
        ROOT / "tools/train_v62_margin.py",
    )
    state = V83.verify_checkpoint_metadata(
        V82, FINAL, expected_step=136, expected_exposure=1181302,
        runtime=runtime,
    )
    model.load_state_dict(state["model"], strict=True)
    model.eval()
    del state

    old_outcomes, old_pairs, old_boundary = V82.score_validation(
        V80, V79, V77, model, device, validation,
        old_mean, old_pc1, old_residual, unigram,
    )
    V83.exact_old_replay_gate(old_outcomes, old_pairs, old_boundary)

    V77.verify_dependency_blobs()
    v76 = V82.imported("v84_v76", V77.V76_SOURCE)
    v75 = V82.imported("v84_v75", V77.V75_SOURCE)
    v65 = V82.imported("v84_v65", V77.V65_SOURCE)
    streams, inventory = T.build_training_streams()
    if inventory != runtime["training_inventory"]:
        raise RuntimeError("V84 TRAIN inventory mismatch")
    frequency = v65.count_training_tokens(streams)
    v76.frequency_count_vector(frequency, require_frozen=True)
    if v75.most_frequent(frequency) != unigram:
        raise RuntimeError("V84 TRAIN unigram mismatch")
    count, mean, m2 = v75.collect_geometry(
        model, device, v75._segments_in_order(streams),
        V83.TRAIN_LEXICAL, v75.TRAIN_BATCH,
    )
    refit_mean, refit_pc1, refit_share = v75.finalize_geometry(
        count, mean, m2, expected_count=V83.TRAIN_LEXICAL,
    )
    profiles = v76.decompose_output_profile(
        model.lm_head.weight, refit_pc1, frequency,
        require_frozen=True,
    )
    refit_residual = profiles["RESIDUAL"]
    if not (
        refit_share == 6126
        and V83.abs_cos_bp(old_pc1, refit_pc1) == 9645
        and V83.abs_cos_bp(old_residual, refit_residual) == 8658
    ):
        raise RuntimeError("V84 refit coordinate geometry changed")

    refit_outcomes, refit_pairs, refit_boundary = V82.score_validation(
        V80, V79, V77, model, device, validation,
        refit_mean, refit_pc1, refit_residual, unigram,
    )
    expected = baseline
    if not (
        refit_outcomes["ORIGINAL"]["CORRECT"] == 2576
        and refit_outcomes["REVERSE"]["CORRECT"] == 2578
        and refit_pairs["PRED_CHANGED"] == 34
        and refit_pairs["SIGN_CHANGED"] == 34
        and refit_pairs["INPUT_INVARIANTS"] == 9170
        and refit_pairs["PERTURBED_PREFIXES"] == 9062
        and refit_pairs["UNCHANGED_PREFIXES"] == 108
        and refit_boundary["CHANGED_WITHIN_1E3"]
        == expected["V83_REFIT_CHANGED_WITHIN_1E3"]
        and refit_boundary["SIGN_WITHIN_1E3"]
        == expected["V83_REFIT_SIGN_WITHIN_1E3"]
        and refit_boundary["BOUNDARY_MAX_NANO_CHANGED"]
        == expected["V83_REFIT_BOUNDARY_MAX_NANO_CHANGED"]
        and refit_boundary["BOUNDARY_MEAN_NANO_CHANGED"]
        == expected["V83_REFIT_BOUNDARY_MEAN_NANO_CHANGED"]
        and refit_boundary["CROSSING_MAX_NANO_CHANGED"]
        == expected["V83_REFIT_CROSSING_MAX_NANO_CHANGED"]
        and refit_boundary["CROSSING_MEAN_NANO_CHANGED"]
        == expected["V83_REFIT_CROSSING_MEAN_NANO_CHANGED"]
    ):
        raise RuntimeError("V84 exact refitted V83 replay failed")

    prefixes = []
    for seg in validation:
        tokens = tuple(seg.token_ids)
        if not tokens or tokens[0] != T.BOS_ID or tokens[-1] != T.EOS_ID:
            raise RuntimeError("V84 frozen VALIDATION boundary mismatch")
        for index in range(1, len(tokens)):
            if 3 <= tokens[index] < V80.VOCAB:
                prefixes.append(tokens[:index])
    if len(prefixes) != 9170:
        raise RuntimeError("V84 matched lexical-position coverage mismatch")

    mean_old = old_mean.to(device=device, dtype=torch.float32)
    pc1_old = old_pc1.to(device=device, dtype=torch.float32)
    residual_old = old_residual.to(device=device, dtype=torch.float32)
    mean_refit = refit_mean.to(device=device, dtype=torch.float32)
    pc1_refit = refit_pc1.to(device=device, dtype=torch.float32)
    residual_refit = refit_residual.to(device=device, dtype=torch.float32)
    counts = empty_counts()
    changed_prefix_total = invariant_total = 0
    taps = []

    def capture(_module, inputs):
        if (
            len(inputs) != 1
            or inputs[0].ndim != 3
            or inputs[0].shape[-1] != V80.MODEL_DIM
        ):
            raise RuntimeError("V84 forward hook hidden shape mismatch")
        taps.append(inputs[0].detach())

    handle = model.lm_head.register_forward_pre_hook(capture)
    try:
        with torch.inference_mode():
            for offset in range(0, 9170, 32):
                original = prefixes[offset:offset + 32]
                transformed = [
                    V77.reverse_history_keep_last(prefix) for prefix in original
                ]
                invariant = V79.pair_invariant_count(original, transformed)
                if invariant != len(original):
                    raise RuntimeError("V84 paired prefix invariants failed")
                invariant_total += invariant
                changed_prefix_total += sum(
                    a != b for a, b in zip(original, transformed)
                )

                old_o = V79.score_prefix_batch(
                    V77, model, device, original, mean_old, pc1_old, taps,
                )
                old_r = V79.score_prefix_batch(
                    V77, model, device, transformed, mean_old, pc1_old, taps,
                )
                new_o = V79.score_prefix_batch(
                    V77, model, device, original, mean_refit, pc1_refit, taps,
                )
                new_r = V79.score_prefix_batch(
                    V77, model, device, transformed, mean_refit, pc1_refit, taps,
                )
                if not all(torch.isfinite(x).all() for x in (old_o, old_r, new_o, new_r)):
                    raise RuntimeError("V84 nonfinite alpha values")

                po_old = (old_o.unsqueeze(1) * residual_old.unsqueeze(0)).argmax(dim=1)
                pr_old = (old_r.unsqueeze(1) * residual_old.unsqueeze(0)).argmax(dim=1)
                po_new = (new_o.unsqueeze(1) * residual_refit.unsqueeze(0)).argmax(dim=1)
                pr_new = (new_r.unsqueeze(1) * residual_refit.unsqueeze(0)).argmax(dim=1)
                old_pred = po_old.ne(pr_old).detach().cpu().tolist()
                refit_pred = po_new.ne(pr_new).detach().cpu().tolist()
                old_sign = torch.sign(old_o).ne(torch.sign(old_r)).detach().cpu().tolist()
                refit_sign = torch.sign(new_o).ne(torch.sign(new_r)).detach().cpu().tolist()
                old_boundary = torch.minimum(
                    old_o.abs().to(dtype=torch.float64),
                    old_r.abs().to(dtype=torch.float64),
                ).detach().cpu().tolist()
                refit_boundary = torch.minimum(
                    new_o.abs().to(dtype=torch.float64),
                    new_r.abs().to(dtype=torch.float64),
                ).detach().cpu().tolist()

                update_counts(
                    counts,
                    old_pred=old_pred, refit_pred=refit_pred,
                    old_sign=old_sign, refit_sign=refit_sign,
                    old_boundary=old_boundary, refit_boundary=refit_boundary,
                )
                del (
                    old_o, old_r, new_o, new_r,
                    po_old, pr_old, po_new, pr_new,
                    old_pred, refit_pred, old_sign, refit_sign,
                    old_boundary, refit_boundary,
                )
    finally:
        handle.remove()
        taps.clear()

    if invariant_total != 9170 or changed_prefix_total != 9062:
        raise RuntimeError("V84 matched input coverage gate failed")
    return finalize_counts(counts)


def compute() -> dict[str, int]:
    # This call is unreachable without the separate, committed permit.
    verify_execution_gate()
    before = fingerprints()
    V83 = imported("v84_frozen_v83", V83_SOURCE)
    baseline = read_json(V83_REPORT)["metrics"]

    # Full V82 and V83 replay gates must pass before matched-set counting.
    V82 = imported("v84_frozen_v82_full", V83.V82_SOURCE)
    v82_metrics, v82_cycle2_sha, v82_final_sha = V82.compute()
    if not (
        v82_metrics == read_json(V82_REPORT)["metrics"]
        and v82_cycle2_sha == before["cycle2"]
        and v82_final_sha == before["final"]
    ):
        raise RuntimeError("V84 V82 independent baseline replay failed")
    replay, replay_fingerprints = V83.compute()
    if replay != baseline or replay_fingerprints != before:
        raise RuntimeError("V84 V83 independent baseline replay failed")

    first = matched_pass(V83, baseline)
    if fingerprints() != before:
        raise RuntimeError("V84 checkpoint changed after first pass")
    second = matched_pass(V83, baseline)
    if first != second or fingerprints() != before:
        raise RuntimeError("V84 repeatability or checkpoint integrity failed")
    return first


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if not args.execute:
        raise RuntimeError("V84 scientific execution disabled by default")
    # Even with --execute, the separately authorized committed permit is
    # mandatory. The current research branch deliberately supplies none.
    metrics = compute()
    print("##### SECTION RESULTS FOR ASSISTANT ######")
    for key, value in sorted(metrics.items()):
        print(f"V84_{key}: {value}")


if __name__ == "__main__":
    main()
