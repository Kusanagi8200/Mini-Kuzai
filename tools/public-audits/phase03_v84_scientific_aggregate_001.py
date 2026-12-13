#!/usr/bin/env python3
"""V84 aggregate-only scientific GOGIT producer (authorization gated).

This module is safe to import for public CPU tests: no checkpoint, dataset,
CUDA, Torch, network or publication is accessed at import time.

The scientific call is deliberately unavailable until the separately
reviewed committed V84 execution permit exists and passes all runtime gates.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTROL = ROOT / "tools/v84_matched_flip_set_control.py"
TOOLS = ROOT / "tools"
MARKER = "##### SECTION RESULTS FOR ASSISTANT ######"
EXPECTED_LEXICAL = 9170
LABELS = ("1E5", "1E4", "1E3")
FAMILIES = ("PRED", "SIGN")
ARMS = ("OLD", "REFIT", "BOTH")

# 6 status/coverage fields + 24 partition/threshold counters = 30 metrics.
# NEITHER is fully determined by coverage and the other partition cells.
PUBLIC_KEYS = (
    "SEMANTIC_VALIDATION_COMPLETE",
    "TRAINING_AUTHORIZED",
    "TRAINING_STARTED",
    "V84_PASS",
    "V84_BLIND_ACCESS",
    "V84_VAL_LEXICAL",
) + tuple(
    f"V84_{family}_{cell}"
    for family in FAMILIES
    for cell in ("BOTH", "OLD_ONLY", "REFIT_ONLY")
) + tuple(
    f"V84_{family}_{arm}_WITHIN_{label}"
    for family in FAMILIES
    for arm in ARMS
    for label in LABELS
)
if len(PUBLIC_KEYS) != 30 or len(set(PUBLIC_KEYS)) != 30:
    raise RuntimeError("V84 public metric schema must have exactly 30 fields")


def public_metrics(raw: dict[str, int]) -> dict[str, int]:
    """Validate the full partition before publishing only permitted aggregates."""
    if str(TOOLS) not in sys.path:
        sys.path.insert(0, str(TOOLS))
    from v84_matched_flip_aggregate import (  # stdlib-only
        empty_counts, finalize_counts,
    )

    if not isinstance(raw, dict) or set(raw) != set(empty_counts()):
        raise ValueError("V84 unreviewed or missing aggregate fields")
    data = finalize_counts(dict(raw))
    if data["COUNT"] != EXPECTED_LEXICAL:
        raise ValueError("V84 coverage changed")
    output = {
        "SEMANTIC_VALIDATION_COMPLETE": 0,
        "TRAINING_AUTHORIZED": 0,
        "TRAINING_STARTED": 0,
        "V84_PASS": 1,
        "V84_BLIND_ACCESS": 0,
        "V84_VAL_LEXICAL": data["COUNT"],
    }
    for key in PUBLIC_KEYS[6:]:
        source_key = key.removeprefix("V84_")
        output[key] = data[source_key]
    if (
        set(output) != set(PUBLIC_KEYS)
        or len(output) != 30
        or any(type(value) is not int or not 0 <= value <= 100_000_000
               for value in output.values())
    ):
        raise ValueError("V84 numeric-only metric schema violation")
    for family in FAMILIES:
        both = output[f"V84_{family}_BOTH"]
        old_only = output[f"V84_{family}_OLD_ONLY"]
        refit_only = output[f"V84_{family}_REFIT_ONLY"]
        if both + old_only != 38 or both + refit_only != 34:
            raise ValueError("V84 public partition projection mismatch")
        neither = EXPECTED_LEXICAL - both - old_only - refit_only
        if neither != data[f"{family}_NEITHER"]:
            raise ValueError("V84 omitted NEITHER is not reconstructible")
    return dict(sorted(output.items()))


def main() -> None:
    if CONTROL.is_symlink() or not CONTROL.is_file():
        raise RuntimeError("V84 reviewed scientific source missing or unsafe")
    # Loading a script by spec_from_file_location does not put its parent
    # directory in sys.path. The frozen V84 control needs the stdlib-only
    # companion module from tools/ during a separately approved matched pass.
    # This path setup imports neither Torch nor any scientific inputs.
    if str(TOOLS) not in sys.path:
        sys.path.insert(0, str(TOOLS))
    # Import does not execute the model. compute() first checks its mandatory
    # committed permit before touching checkpoints or importing torch.
    spec = importlib.util.spec_from_file_location("v84_reviewed_execution", CONTROL)
    if spec is None or spec.loader is None:
        raise RuntimeError("V84 scientific source unavailable")
    source = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(source)
    metrics = public_metrics(source.compute())
    print(MARKER)
    for key, value in metrics.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
