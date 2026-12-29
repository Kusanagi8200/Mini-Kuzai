"""V87-A comparative scoring contract; no inference, I/O of samples or publication.

The caller supplies the two ordered private batches and the historical
VALIDATION lexicon. Provenance, decoding validity, checkpoint identity and
execution authorization remain the responsibility of the qualified runner.
Only aggregate numeric results leave this function.
"""
from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path

SEEDS = (6301, 6303, 6305, 6308)
SLOTS = 6
SAMPLES = 24
MAX_NEW = 96
EOS_ID = 2
VOCAB_SIZE = 1024
SCREEN_BLOB = "13d243c8ae626d61ae08e26ee7deb354ab755adb"
ROOT = Path(__file__).resolve().parents[1]
FIELDS = frozenset({
    "id", "seed", "slot", "prompt", "output", "tokens",
    "eos", "utf8_valid", "role_leak",
})
METRICS = {
    "EOS": "AUTO_EOS",
    "UTF8_INVALID": "AUTO_UTF8_INVALID",
    "ROLE_LEAK": "AUTO_ROLE_LEAK",
    "ZERO_WORD": "AUTO_ZERO_WORD_OUTPUTS",
    "SUSPECT": "AUTO_SUSPECT_OUTPUTS",
    "LEXICAL_COVER_BP": "AUTO_REF_WORD_COVER_BP",
    "REPEAT3_BP": "AUTO_REPEAT3_BP",
    "REPEAT8_BP": "AUTO_REPEAT8_BP",
    "MEAN_LEN_X100": "AUTO_MEAN_LEN_X100",
}


def _screen():
    path = ROOT / "tools/public-audits/phase03_v63_automatic_language_screen_001.py"
    data = path.read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()
    if blob != SCREEN_BLOB:
        raise RuntimeError("Frozen V63 screen identity mismatch")
    spec = importlib.util.spec_from_file_location("v87_frozen_v63_screen", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Frozen V63 screen unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if (module.T.EOS_ID, module.T.VOCAB_SIZE) != (EOS_ID, VOCAB_SIZE):
        raise RuntimeError("Frozen tokenizer constants mismatch")
    return module


def _validate(rows, side):
    if type(rows) is not list or len(rows) != SAMPLES:
        raise ValueError(f"{side}: expected 24 rows")
    prompts = []
    for index, row in enumerate(rows):
        seed, slot = SEEDS[index // SLOTS], index % SLOTS
        fail = f"{side}: invalid row {index + 1}"
        if type(row) is not dict or set(row) != FIELDS:
            raise ValueError(fail)
        if (row["id"] != f"S{index + 1:03d}"
                or type(row["seed"]) is not int or row["seed"] != seed
                or type(row["slot"]) is not int or row["slot"] != slot
                or type(row["prompt"]) is not str or not row["prompt"].strip()
                or type(row["output"]) is not str
                or any(type(row[k]) is not bool for k in ("eos", "utf8_valid", "role_leak"))):
            raise ValueError(fail)
        try:
            row["prompt"].encode("utf-8")
            row["output"].encode("utf-8")
        except UnicodeError:
            raise ValueError(fail) from None
        tokens = row["tokens"]
        if (type(tokens) is not list or not 1 <= len(tokens) <= MAX_NEW
                or any(type(t) is not int or not 0 <= t < VOCAB_SIZE for t in tokens)
                or EOS_ID in tokens[:-1]
                or row["eos"] != (tokens[-1] == EOS_ID)
                or (not row["eos"] and len(tokens) != MAX_NEW)):
            raise ValueError(fail)
        if row["role_leak"] != ("USER:\n" in row["output"] or "MINI-KUZAI:\n" in row["output"]):
            raise ValueError(fail)
        # Decoding validity is the original tokenizer's recorded flag, not
        # inferred from the possibly replacement-decoded output string.
        if index < SLOTS:
            prompts.append(row["prompt"])
        elif row["prompt"] != prompts[slot]:
            raise ValueError(f"{side}: prompt changed across seeds")
    return prompts


def compare(baseline, candidate, lexicon):
    """Return bounded aggregate evidence, including scientifically negative results."""
    if _validate(baseline, "baseline") != _validate(candidate, "candidate"):
        raise ValueError("Matched prompt order mismatch")
    if type(lexicon) not in (set, frozenset) or not lexicon:
        raise ValueError("Reference lexicon required")
    if any(type(w) is not str or not w or w != w.lower() for w in lexicon):
        raise ValueError("Invalid reference lexicon")
    screen = _screen()
    if not screen.FUNCTION_WORDS.issubset(lexicon):
        raise ValueError("Historical function words missing")
    result = {
        "COMPARISON_CONTRACT_PASS": 1,
        "PRIMARY_GENERATIONS": 48,
        "PAIRS": 24,
        "SEMANTIC_VALIDATION_COMPLETE": 0,
        "TRAINING_AUTHORIZED": 0,
    }
    paired = []
    for prefix, rows in (("BASE", baseline), ("CAND", candidate)):
        scores = screen.compute(rows, lexicon)
        flags = [screen.analyze_text(row["output"], lexicon)["suspect"] for row in rows]
        if scores["AUTO_SAMPLES"] != SAMPLES or sum(flags) != scores["AUTO_SUSPECT_OUTPUTS"]:
            raise RuntimeError("Historical screen aggregate mismatch")
        paired.append(flags)
        for key, old in METRICS.items():
            result[f"{prefix}_{key}"] = scores[old]
    for name, pair in (
        ("BOTH_NON_SUSPECT", (0, 0)),
        ("SUSPECT_TO_NON_SUSPECT", (1, 0)),
        ("NON_SUSPECT_TO_SUSPECT", (0, 1)),
        ("BOTH_SUSPECT", (1, 1)),
    ):
        result[f"PAIR_{name}"] = sum(p == pair for p in zip(*paired))
    result["CAND_NON_SUSPECT"] = SAMPLES - result["CAND_SUSPECT"]
    result["SCREEN_PASS"] = int(
        result["CAND_UTF8_INVALID"] == 0
        and result["CAND_ROLE_LEAK"] == 0
        and result["CAND_ZERO_WORD"] == 0
        and result["CAND_NON_SUSPECT"] >= 18
    )
    if any(type(v) is not int or v < 0 or v > 100_000_000 for v in result.values()):
        raise RuntimeError("Non-numeric or unbounded comparison metric")
    return result
