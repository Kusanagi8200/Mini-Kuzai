#!/usr/bin/env python3
"""V84 matched event partitions: CPU-only, stdlib, ephemeral batch inputs.

This library has no model, checkpoint, dataset, filesystem or network access.
Only aggregate integer counters are retained between batches.
"""
from __future__ import annotations

import math

from v84_public_flip_set_math import validate_partition

BATCH_LIMIT = 32
THRESHOLDS = ((1e-5, "1E5"), (1e-4, "1E4"), (1e-3, "1E3"))
FAMILIES = ("PRED", "SIGN")
CELLS = ("BOTH", "OLD_ONLY", "REFIT_ONLY", "NEITHER")


def empty_counts() -> dict[str, int]:
    result = {"COUNT": 0}
    for family in FAMILIES:
        for cell in CELLS:
            result[f"{family}_{cell}"] = 0
        for _threshold, label in THRESHOLDS:
            for arm in ("OLD", "REFIT", "BOTH"):
                result[f"{family}_{arm}_WITHIN_{label}"] = 0
    return result


def _check_batch(*arrays: list) -> int:
    n = len(arrays[0])
    if not 1 <= n <= BATCH_LIMIT or any(len(a) != n for a in arrays):
        raise ValueError("V84 batch size/order mismatch")
    for events in arrays[:4]:
        if any(type(event) is not bool for event in events):
            raise ValueError("V84 boolean event required")
    for distances in arrays[4:]:
        if any(
            type(value) not in (int, float)
            or not math.isfinite(value)
            or value < 0
            for value in distances
        ):
            raise ValueError("V84 invalid numerical margin")
    return n


def update_counts(
    counts: dict[str, int],
    *,
    old_pred: list[bool],
    refit_pred: list[bool],
    old_sign: list[bool],
    refit_sign: list[bool],
    old_boundary: list[float],
    refit_boundary: list[float],
) -> None:
    n = _check_batch(
        old_pred, refit_pred, old_sign, refit_sign,
        old_boundary, refit_boundary,
    )
    if set(counts) != set(empty_counts()) or any(
        type(value) is not int or value < 0 for value in counts.values()
    ):
        raise ValueError("V84 counter schema invalid")
    if counts["COUNT"] + n > 9170:
        raise ValueError("V84 count exceeds frozen population")

    increment = empty_counts()
    increment["COUNT"] = n
    for family, old, refit in (
        ("PRED", old_pred, refit_pred),
        ("SIGN", old_sign, refit_sign),
    ):
        for o, r, d_old, d_refit in zip(
            old, refit, old_boundary, refit_boundary
        ):
            cell = (
                "BOTH" if o and r else
                "OLD_ONLY" if o else
                "REFIT_ONLY" if r else "NEITHER"
            )
            increment[f"{family}_{cell}"] += 1
            for threshold, label in THRESHOLDS:
                old_near = d_old <= threshold
                refit_near = d_refit <= threshold
                increment[f"{family}_OLD_WITHIN_{label}"] += int(o and old_near)
                increment[f"{family}_REFIT_WITHIN_{label}"] += int(r and refit_near)
                increment[f"{family}_BOTH_WITHIN_{label}"] += int(
                    o and r and old_near and refit_near
                )
    for key, value in increment.items():
        counts[key] += value


def finalize_counts(counts: dict[str, int]) -> dict[str, int]:
    if set(counts) != set(empty_counts()) or counts["COUNT"] != 9170:
        raise ValueError("V84 lexical coverage mismatch")
    for family in FAMILIES:
        validate_partition(
            both=counts[f"{family}_BOTH"],
            old_only=counts[f"{family}_OLD_ONLY"],
            refit_only=counts[f"{family}_REFIT_ONLY"],
            neither=counts[f"{family}_NEITHER"],
        )
        for arm, total in (
            ("OLD", 38),
            ("REFIT", 34),
            ("BOTH", counts[f"{family}_BOTH"]),
        ):
            sequence = [
                counts[f"{family}_{arm}_WITHIN_{label}"]
                for _threshold, label in THRESHOLDS
            ]
            if sequence != sorted(sequence) or not all(
                type(x) is int and 0 <= x <= total for x in sequence
            ):
                raise ValueError("V84 cumulative boundary invariant failed")
        for _threshold, label in THRESHOLDS:
            if counts[f"{family}_BOTH_WITHIN_{label}"] > min(
                counts[f"{family}_OLD_WITHIN_{label}"],
                counts[f"{family}_REFIT_WITHIN_{label}"],
            ):
                raise ValueError("V84 both-coordinate boundary invariant failed")
    return dict(counts)
