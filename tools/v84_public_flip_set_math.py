#!/usr/bin/env python3
"""V84 public CPU-only combinatorial gates for future matched-coordinate flip sets.

No model, corpus, checkpoint, tokenizer or per-position input is accepted.
These functions validate numeric totals only; no scientific run is performed.
"""
from __future__ import annotations

VAL_LEXICAL = 9170
INHERITED_FLIPS = 38
REFITTED_FLIPS = 34


def _count(value: int, name: str) -> int:
    if type(value) is not int or not 0 <= value <= VAL_LEXICAL:
        raise ValueError(f"Invalid nonnegative count: {name}")
    return value


def overlap_bounds(*, old: int = INHERITED_FLIPS, refit: int = REFITTED_FLIPS,
                   total: int = VAL_LEXICAL) -> tuple[int, int]:
    old, refit, total = (
        _count(old, "old"), _count(refit, "refit"), _count(total, "total")
    )
    if old > total or refit > total:
        raise ValueError("Event count exceeds population")
    return max(0, old + refit - total), min(old, refit)


def validate_partition(*, both: int, old_only: int, refit_only: int,
                       neither: int, old: int = INHERITED_FLIPS,
                       refit: int = REFITTED_FLIPS,
                       total: int = VAL_LEXICAL) -> dict[str, int]:
    counts = {
        name: _count(value, name)
        for name, value in {
            "both": both, "old_only": old_only, "refit_only": refit_only,
            "neither": neither, "old": old, "refit": refit, "total": total,
        }.items()
    }
    low, high = overlap_bounds(old=old, refit=refit, total=total)
    if not (
        counts["old_only"] + both == old
        and counts["refit_only"] + both == refit
        and both + old_only + refit_only + neither == total
        and low <= both <= high
    ):
        raise ValueError("Inconsistent matched-coordinate event partition")
    return {
        "both": both,
        "old_only": old_only,
        "refit_only": refit_only,
        "neither": neither,
        "old_total": old,
        "refit_total": refit,
        "population": total,
    }
