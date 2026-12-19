#!/usr/bin/env python3
"""V85 CPU engineering adapter. CLI operates on generated synthetic fixtures only."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
CONTEXT_LENGTH = 2048
SCHEMA = 1
PINNED = {
    "mini_kuzai/tokenizer_v56.py": "e36589a107fec75d13e77c0c88e03da337fab88f",
    "mini_kuzai/phase03_conversation.py": "6da3a9b9bdf85f91be297ee839bb1ba647156bc3",
    "mini_kuzai/phase03_segmentation.py": "c8f935901bba69ee3acdd9959c28cf2b5e3e325f",
    "mini_kuzai/phase03_v62_trainer.py": "d16da9eea359e5af50335e5b7d0745094ce9585b",
}
SOURCE_FILES = (
    "tools/v85_cpu_adapter.py",
    "tests/test_v85_cpu_adapter.py",
    ".github/workflows/v85-cpu-adapter.yml",
    *PINNED,
)


def canonical(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def source_manifest():
    result = {}
    for name in SOURCE_FILES:
        path = ROOT / name
        if not path.is_file() or path.is_symlink():
            raise RuntimeError(f"Missing or symlinked source: {name}")
        data = path.read_bytes()
        if name in PINNED:
            git_blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
            if git_blob != PINNED[name]:
                raise RuntimeError(f"Historical source mismatch: {name}")
        result[name] = sha256(data)
    return result


def modules():
    source_manifest()
    from mini_kuzai import phase03_conversation as conv
    from mini_kuzai import phase03_segmentation as seg
    from mini_kuzai import tokenizer_v56 as tok
    return conv, seg, tok


def synthetic_tokenizer():
    _, _, tok = modules()
    # Fixed, invented merges; no fitting or frozen tokenizer artifact access.
    return tok.ByteBPETokenizer(
        pretokenizer="whitespace",
        merges=[tok.MergeRule(100, 101, 259), tok.MergeRule(259, 102, 260)],
    )


def pair(user, assistant):
    return [{"role": "user", "content": user},
            {"role": "assistant", "content": assistant}]


def fixtures():
    return {
        "merges": pair("abc ab abc", "abc"),
        "unicode": pair("café Ω 😀", "日本語\tabc\n"),
        "whitespace": pair("  abc \t ab\n", "a  b"),
        "exact_context": pair("x" * 2025, "y"),
        "multiple_segments": pair("x" * 1024, "y") * 3,
        "multiple_pairs": pair("abc", "ab") + pair("2", "3") + pair("4", "5"),
    }


def encode_segments(tokenizer, messages):
    conv, seg, _ = modules()
    segments = seg.segment_messages(
        messages, serialize_messages=conv.serialize_messages,
        validate_messages=conv.validate_messages,
        count_text=lambda text: len(tokenizer.encode(text)),
        context_length=CONTEXT_LENGTH,
    )
    records = []
    for segment in segments:
        ids = tokenizer.encode(conv.serialize_messages(list(segment.messages)),
                               add_bos=True, add_eos=True)
        if (len(ids) != segment.token_count or len(ids) > CONTEXT_LENGTH
                or ids[0] != 1 or ids[-1] != 2):
            raise RuntimeError("Segment/token count or BOS/EOS mismatch")
        if any(type(token) is not int or not 0 <= token < tokenizer.vocab_size
               for token in ids):
            raise RuntimeError("Invalid token ID")
        records.append({
            "segment_index": segment.segment_index,
            "pair_start": segment.pair_start,
            "pair_end": segment.pair_end,
            "token_ids": ids,
        })
    return records


def manifest():
    tokenizer = synthetic_tokenizer()
    return {
        "schema": SCHEMA, "scope": "SYNTHETIC_ONLY",
        "context_length": CONTEXT_LENGTH,
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "system": platform.system(), "machine": platform.machine(),
        "sources_sha256": source_manifest(),
        "fixture_sha256": sha256(canonical(fixtures())),
        "tokenizer_sha256": sha256(canonical(tokenizer.to_dict())),
    }


def cache_key():
    return "v85-adapter-v1-" + sha256(canonical(manifest()))


def expected_payload():
    tokenizer = synthetic_tokenizer()
    return {
        "identity": manifest(),
        "records": {name: encode_segments(tokenizer, messages)
                    for name, messages in fixtures().items()},
    }


def build_cache(path):
    if path.exists() or path.is_symlink():
        raise RuntimeError("Refusing to overwrite cache")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(canonical(expected_payload()))


def verify_cache(path):
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 1024 * 1024:
        raise RuntimeError("Missing or invalid cache file")
    actual = path.read_bytes()
    expected = canonical(expected_payload())
    if actual != expected:
        raise RuntimeError("Cache differs from independently recomputed canonical bytes")
    return sha256(actual)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("key")
    build = sub.add_parser("build")
    build.add_argument("--cache", required=True, type=Path)
    verify = sub.add_parser("verify")
    verify.add_argument("--cache", required=True, type=Path)
    verify.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "key":
        print(cache_key())
    elif args.command == "build":
        build_cache(args.cache)
    else:
        digest = verify_cache(args.cache)
        data = expected_payload()
        records = [r for group in data["records"].values() for r in group]
        hit = os.environ["CACHE_HIT"]
        if hit not in {"true", "false", ""}:
            raise RuntimeError("Unexpected cache hit flag")
        result = {
            "step_id": "V85-CPU-ADAPTER-SYNTHETIC-001",
            "status": "ENGINEERING_PREFLIGHT_ONLY",
            "schema_version": SCHEMA,
            "identity": data["identity"],
            "source_commit": os.environ["GITHUB_SHA"],
            "run_id": int(os.environ["GITHUB_RUN_ID"]),
            "run_attempt": int(os.environ["GITHUB_RUN_ATTEMPT"]),
            "cache_key": cache_key(), "cache_sha256": digest,
            "metrics": {
                "V85_CPU_ADAPTER_PASS": 1,
                "V85_SYNTHETIC_FIXTURES": len(data["records"]),
                "V85_SYNTHETIC_SEGMENTS": len(records),
                "V85_SYNTHETIC_TOKENS": sum(len(r["token_ids"]) for r in records),
                "V85_CACHE_EXACT_HIT": int(hit == "true"),
                "SCIENTIFIC_EXECUTION": 0, "TRAINING_STARTED": 0,
                "TRAINING_AUTHORIZED": 0, "V85_BLIND_ACCESS": 0,
                "V85_STARTED": 0,
            },
            "next_action": "REVIEW_DATA_RELEASE_AND_V85_PROTOCOL",
        }
        args.output.write_bytes(canonical(result))
        args.output.with_suffix(".json.sha256").write_text(
            f"{sha256(args.output.read_bytes())}  {args.output.name}\n",
            encoding="ascii",
        )
        print(canonical(result).decode("utf-8"), end="")


if __name__ == "__main__":
    if sys.version_info[:2] != (3, 12):
        raise SystemExit("Synthetic preflight requires Python 3.12")
    main()
