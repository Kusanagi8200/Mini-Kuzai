#!/usr/bin/env python3
"""V86 synthetic-only CPU preflight. No data loader, model, or execution gate."""
from __future__ import annotations

import ast
import hashlib
import itertools
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from types import SimpleNamespace
import argparse

ROOT = Path(__file__).resolve().parents[1]
CONTEXT = 2048
PINS = {
    "mini_kuzai/tokenizer_v56.py": "e36589a107fec75d13e77c0c88e03da337fab88f",
    "mini_kuzai/phase03_conversation.py": "6da3a9b9bdf85f91be297ee839bb1ba647156bc3",
    "mini_kuzai/phase03_segmentation.py": "c8f935901bba69ee3acdd9959c28cf2b5e3e325f",
    "mini_kuzai/phase03_v62_trainer.py": "d16da9eea359e5af50335e5b7d0745094ce9585b",
    "config/v85-cpu-tensor-requirements.txt": "be056563e6427331f6e4e12a750e50e6d88e1e6d",
    "config/v85-controlled-cpu-allowlist.json": "54143629d960331e30e298384d6295a6b6dc6d83",
    "docs/V86-CONTROLLED-BOUNDARY-PROTOCOL-001.md": "e4bbf6e5a356fc473f9ac5aca63a654c61b3ab47",
    "automation/dev-flow/receipts/V86-start.json": "9f8e7dede8e328d7529aefd8cb70188ad69e967b",
}
NEW_FILES = (
    "tools/v86_controlled_cpu_preflight.py",
    "tools/v86_controlled_cpu_preflight_aggregate.py",
    ".github/workflows/v86-controlled-cpu-preflight.yml",
    "docs/V86-CONTROLLED-CPU-WORKFLOW-PREFLIGHT-001.md",
)
ALLOWED = set(PINS) | set(NEW_FILES)
RULES = ((100, 101, 259), (259, 102, 260), (100, 100, 261), (13, 13, 262))
FLAGS = {
    "SCIENTIFIC_EXECUTION": 0, "TRAINING_AUTHORIZED": 0,
    "TRAINING_STARTED": 0, "BLIND_ACCESS": 0, "CHECKPOINT_ACCESS": 0,
    "EXTERNAL_POOL_ACCESS": 0, "REAL_CORPUS_ACCESS": 0,
}


def require(condition, code):
    if not condition:
        raise RuntimeError(code)


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_scope():
    present = set()
    for folder, dirs, files in os.walk(ROOT):
        if Path(folder) == ROOT:
            dirs[:] = [d for d in dirs if d != ".git"]
            files = [f for f in files if f != ".git"]
        for name in dirs + files:
            require(not (Path(folder) / name).is_symlink(), "SYMLINK")
        for name in files:
            present.add((Path(folder) / name).relative_to(ROOT).as_posix())
    require(present == ALLOWED, "SPARSE_CHECKOUT_SCOPE")
    hashes = {}
    for name in sorted(ALLOWED):
        path = ROOT / name
        raw = path.read_bytes()
        require(len(raw) < 1024 * 1024, "SOURCE_SIZE")
        if name in PINS:
            blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
            require(blob == PINS[name], "PIN_MISMATCH")
        hashes[name] = digest(raw)
    require(hashes["config/v85-controlled-cpu-allowlist.json"] ==
            "262a9c5d9da852b8af639a961b4b5ce2e4ee8ad9c2e2b09f6fd8672096025208", "ALLOWLIST_SHA256")
    scope = json.loads((ROOT / "config/v85-controlled-cpu-allowlist.json").read_bytes())
    require(all(scope[k] is False for k in ("training_authorized", "scientific_execution_authorized",
                                           "public_external_pool_authorized", "blind_authorized")), "ALLOWLIST_GATE")
    require(len(scope["data_files"]) == 38, "ALLOWLIST_COUNT")
    require({k: sum(x["split"] == k for x in scope["data_files"])
             for k in ("train", "validation", "tokenizer")} ==
            {"train": 19, "validation": 18, "tokenizer": 1}, "ALLOWLIST_SPLITS")
    receipt = json.loads((ROOT / "automation/dev-flow/receipts/V86-start.json").read_bytes())
    require(receipt["step"] == "V86" and receipt["status"] == "PUBLISHED"
            and receipt["command"] == "START-DEV-FLOW", "START_RECEIPT")
    require(not (ROOT / "data").exists() and not (ROOT / "mini_kuzai/__init__.py").exists(), "DATA_OR_INIT_PRESENT")
    return hashes


def reference(conv, seg, torch):
    # Execute only five reviewed function bodies, not the trainer module.
    raw = (ROOT / "mini_kuzai/phase03_v62_trainer.py").read_bytes()
    names = {"encode_messages", "_segment_messages", "_intermediate_boundary_indices",
             "pad_batch", "build_boundary_masks"}
    nodes = [n for n in ast.parse(raw).body if isinstance(n, ast.FunctionDef) and n.name in names]
    require(len(nodes) == len(names) and {n.name for n in nodes} == names, "REFERENCE_SELECTION")
    env = dict(CONV=conv, SEG=seg, torch=torch, FrozenSegment=SimpleNamespace,
               CONTEXT_LENGTH=CONTEXT, PAD_ID=0, EOS_ID=2, BOS_ID=1)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<pinned-functions>", "exec"), env)
    return env


class IndependentTokenizer:
    """Fixed synthetic byte-BPE encoder, using an independent group/slice algorithm."""
    def __init__(self):
        self.table = {n + 3: bytes([n]) for n in range(256)}
        for left, right, new in RULES:
            self.table[new] = self.table[left] + self.table[right]

    def encode(self, text):
        output = [1]
        for _, group in itertools.groupby(text, key=str.isspace):
            ids = [b + 3 for b in "".join(group).encode("utf-8")]
            for left, right, new in RULES:
                pos = 0
                while pos < len(ids) - 1:
                    if ids[pos:pos + 2] == [left, right]:
                        ids[pos:pos + 2] = [new]
                    pos += 1
            output.extend(ids)
        return output + [2]

    def decode(self, ids):
        require(ids[0] == 1 and ids[-1] == 2, "BOS_EOS")
        return b"".join(self.table[i] for i in ids[1:-1]).decode("utf-8")


def sections(messages):
    require(bool(messages) and len(messages) % 2 == 0, "PAIR_COUNT")
    result = []
    for i, message in enumerate(messages):
        role = "user" if i % 2 == 0 else "assistant"
        require(message["role"] == role and isinstance(message["content"], str)
                and bool(message["content"].strip()), "ROLE_CONTENT")
        result.append(("USER:\n" if i % 2 == 0 else "MINI-KUZAI:\n") + message["content"])
    return result


def pack(messages, tokenizer):
    parts = sections(messages)
    first, out = 0, []
    while first < len(parts) // 2:
        last = first + 1
        ids = tokenizer.encode("\n\n".join(parts[first * 2:last * 2]))
        require(len(ids) <= CONTEXT, "OVERSIZED_PAIR")
        while last < len(parts) // 2:
            trial = tokenizer.encode("\n\n".join(parts[first * 2:(last + 1) * 2]))
            if len(trial) > CONTEXT:
                break
            last += 1
            ids = trial
        out.append((first, last, ids))
        first = last
    return out


def offsets(messages, ids, tokenizer):
    parts = sections(messages)
    boundaries = [len("\n\n".join(parts[:end]).encode("utf-8"))
                  for end in range(2, len(parts), 2)]
    cursor = 0
    ends = {}
    for position, token in enumerate(ids[1:-1], 1):
        cursor += len(tokenizer.table[token])
        ends[cursor] = position
    require(tokenizer.decode(ids) == "\n\n".join(parts), "DECODE")
    require(all(b in ends for b in boundaries), "BOUNDARY_ALIGNMENT")
    return tuple(ends[b] for b in boundaries)


def masks(batch, index):
    require(1 <= len(batch) <= 8, "BATCH_SIZE")
    width = max(len(row.token_ids) for row in batch)
    require(width <= CONTEXT, "CONTEXT")
    rows, terminals, intermediates = [], [], []
    seen = set()
    for row in batch:
        ids = row.token_ids
        key = (row.stream, row.source_id, row.segment_index)
        require(key not in seen and key in index, "BOUNDARY_KEY")
        seen.add(key)
        require(2 <= len(ids) <= CONTEXT and ids[0] == 1 and ids[-1] == 2
                and all(3 <= i < 1024 for i in ids[1:-1]), "TOKEN_INVARIANT")
        mid = index[key]
        require(len(set(mid)) == len(mid) and all(0 <= i < len(ids) - 2 for i in mid), "BOUNDARY_RANGE")
        padded = list(ids) + [0] * (width - len(ids))
        t = [False] * (width - 1)
        m = [False] * (width - 1)
        t[len(ids) - 2] = True
        for position in mid:
            m[position] = True
        require(all(not (a or b) or target != 0
                    for a, b, target in zip(t, m, padded[1:]))
                and not any(a and b for a, b in zip(t, m)), "MASK_INVARIANT")
        rows.append(padded)
        terminals.append(t)
        intermediates.append(m)
    return rows, terminals, intermediates


def pair(user, assistant):
    return [{"role": "user", "content": user}, {"role": "assistant", "content": assistant}]


def fixtures():
    train = [
        pair("abc ab abc", "abc"),
        pair("café Ω 😀", "日本語\tabc\n"),
        pair("  abc \t ab\n", "a  b"),
        # The synthetic newline merge reduces the literal overhead by one ID.
        pair("x" * 2026, "y"),
        pair("x" * 1024, "y") * 3,
        pair("abc", "ab") + pair("2", "3") + pair("4", "5"),
        *[pair(f"a{i}", f"b{i}") + pair("z", "終") for i in range(4)],
    ]
    validation = [pair("synthetic validation", "abc"), pair("別", "Ω")]
    return {"train": [(f"s-t-{i}", f"g-t-{i}", row) for i, row in enumerate(train)],
            "validation": [(f"s-v-{i}", f"g-v-{i}", row) for i, row in enumerate(validation)]}


def guard_splits(data):
    ids, groups = {}, {}
    for split in ("train", "validation"):
        rows = data[split]
        ids[split] = {r[0] for r in rows}
        groups[split] = {r[1] for r in rows}
        require(len(ids[split]) == len(rows), "DUPLICATE_ID")
    require(not ids["train"] & ids["validation"], "CROSS_SPLIT_ID")
    require(not groups["train"] & groups["validation"], "CROSS_SPLIT_GROUP")


def must_fail(call, types, code):
    try:
        call()
    except types:
        return
    raise RuntimeError(code)


def run():
    source_hashes = verify_scope()
    require(sys.version_info[:2] == (3, 12) and platform.machine() == "x86_64", "PYTHON_RUNTIME")
    import torch
    from mini_kuzai import phase03_conversation as conv
    from mini_kuzai import phase03_segmentation as seg
    from mini_kuzai import tokenizer_v56 as tok
    require(torch.__version__ == "2.6.0+cpu" and torch.version.cuda is None
            and not torch.cuda.is_available(), "CPU_RUNTIME")
    torch.set_num_threads(1)
    ref = reference(conv, seg, torch)
    historical = tok.ByteBPETokenizer(pretokenizer="whitespace",
                                     merges=[tok.MergeRule(*r) for r in RULES])
    independent = IndependentTokenizer()
    data = fixtures()
    guard_splits(data)
    totals, train, index = {}, [], {}
    for split, records in data.items():
        total = {"records": len(records), "segments": 0, "exposure": 0,
                 "lexical": 0, "predicted": 0}
        for source_id, _, messages in records:
            text = "\n\n".join(sections(messages))
            require(text == conv.serialize_messages(messages), "SERIALIZATION")
            expected = pack(messages, independent)
            actual = seg.segment_messages(messages, serialize_messages=conv.serialize_messages,
                                          validate_messages=conv.validate_messages,
                                          count_text=lambda t: len(historical.encode(t)),
                                          context_length=CONTEXT)
            pinned = ref["_segment_messages"](historical, messages)
            require(len(expected) == len(actual) == len(pinned), "SEGMENT_COUNT")
            for number, (a, b, ids) in enumerate(expected):
                item = actual[number]
                segment_messages = messages[a * 2:b * 2]
                raw = "\n\n".join(sections(segment_messages))
                require((item.segment_index, item.pair_start, item.pair_end, item.token_count) ==
                        (number, a, b, len(ids)), "SEGMENT_BOUNDARIES")
                require(pinned[number] == (number, ids) and
                        historical.encode(raw, add_bos=True, add_eos=True) == ids, "ORDERED_TOKEN_PARITY")
                require(independent.decode(ids) == raw == historical.decode(ids), "LOSSLESS_DECODE")
                total["segments"] += 1
                total["exposure"] += len(ids)
                total["lexical"] += len(ids) - 2
                total["predicted"] += len(ids) - 1
                if split == "train":
                    positions = offsets(segment_messages, ids, independent)
                    require(positions == ref["_intermediate_boundary_indices"](historical, segment_messages, ids),
                            "BYTE_BOUNDARY_PARITY")
                    key = ("SYNTH_TRAIN", source_id, number)
                    index[key] = positions
                    train.append(SimpleNamespace(stream=key[0], source_id=key[1], segment_index=number,
                                                 exposure_tokens=len(ids), token_ids=ids))
        totals[split] = total
    require(any(len(row.token_ids) == CONTEXT for row in train), "EXACT_CONTEXT_COVERAGE")
    require(len(train) > 8 and len(train) % 8 != 0, "REMAINDER_COVERAGE")
    schedules = []
    for size in (1, 8):
        result = {"exposure": 0, "predicted": 0, "terminal": 0, "intermediate": 0,
                  "batches": 0, "array_mismatches": 0}
        for start in range(0, len(train), size):
            batch = train[start:start + size]
            rows, terminals, intermediates = masks(batch, index)
            rb, exposure, predicted = ref["pad_batch"](batch, torch.device("cpu"))
            rt, ri = ref["build_boundary_masks"](batch, rb, index)
            require(rb.tolist() == rows and rt.tolist() == terminals and ri.tolist() == intermediates,
                    "ARRAY_PARITY")
            require(exposure == sum(len(r.token_ids) for r in batch) and
                    predicted == exposure - len(batch), "EXPOSURE_PARITY")
            result["exposure"] += exposure
            result["predicted"] += predicted
            result["terminal"] += sum(sum(row) for row in terminals)
            result["intermediate"] += sum(sum(row) for row in intermediates)
            result["batches"] += 1
        schedules.append(result)
    require({k: v for k, v in schedules[0].items() if k != "batches"} ==
            {k: v for k, v in schedules[1].items() if k != "batches"}, "SCHEDULE_PARITY")
    require(schedules[0]["terminal"] == totals["train"]["segments"] and
            schedules[0]["exposure"] == totals["train"]["exposure"] and
            schedules[0]["predicted"] == totals["train"]["predicted"], "COUNT_INVARIANT")
    # Negative fixtures on both sides: oversized pair, invalid boundary, invalid split and mask.
    large = pair("x" * 2048, "y")
    must_fail(lambda: pack(large, independent), RuntimeError, "OVERSIZE_NOT_REJECTED")
    must_fail(lambda: ref["_segment_messages"](historical, large), ValueError, "REF_OVERSIZE_NOT_REJECTED")
    crossed = pair("z", "x\n") + pair("k", "j")
    ids = independent.encode("\n\n".join(sections(crossed)))
    must_fail(lambda: offsets(crossed, ids, independent), RuntimeError, "ALIGNMENT_NOT_REJECTED")
    must_fail(lambda: ref["_intermediate_boundary_indices"](historical, crossed, ids),
              RuntimeError, "REF_ALIGNMENT_NOT_REJECTED")
    dup = {"train": data["train"], "validation": [data["train"][0]]}
    must_fail(lambda: guard_splits(dup), RuntimeError, "SPLIT_NOT_REJECTED")
    must_fail(lambda: masks([train[0], train[0]], index), RuntimeError, "DUP_NOT_REJECTED")
    must_fail(lambda: masks([train[0]], {}), RuntimeError, "MISSING_INDEX_NOT_REJECTED")
    must_fail(lambda: masks([train[0]], {next(iter(index)): (len(train[0].token_ids)-2,)}),
              RuntimeError, "TERMINAL_OVERLAP_NOT_REJECTED")
    require(verify_scope() == source_hashes, "SOURCE_CHANGED")
    return {
        "schema_version": 1, "step_id": "V86-CONTROLLED-CPU-WORKFLOW-PREFLIGHT-001",
        "scope": "SYNTHETIC_ONLY", "status": "ENGINEERING_PREFLIGHT_PASS",
        "source_commit": os.environ["GITHUB_SHA"], "pr_head": os.environ["V86_PR_HEAD"],
        "run_id": int(os.environ["GITHUB_RUN_ID"]), "run_attempt": int(os.environ["GITHUB_RUN_ATTEMPT"]),
        "replica": int(os.environ["V86_REPLICA"]), "runtime": {"python": platform.python_version(),
        "torch": torch.__version__, "machine": platform.machine(), "cuda": False},
        "sources_sha256": source_hashes, "historical_git_blobs": PINS,
        "metrics": {"train": totals["train"], "validation": totals["validation"],
                    "batch_1": schedules[0], "batch_8": schedules[1],
                    "negative_checks": 8, "source_scope_pass": 1, "array_parity_pass": 1,
                    "split_disjoint_pass": 1, "exact_context_pass": 1, "remainder_batch_pass": 1,
                    **FLAGS},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    require(os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted",
            "HOSTED_ONLY")
    require(os.environ.get("V86_REPLICA") in {"1", "2"}, "REPLICA_ID")
    require(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
            == os.environ["GITHUB_SHA"], "CHECKOUT_SHA")
    require(bool(os.environ.get("RUNNER_TEMP")) and args.output.resolve().parent == Path(os.environ["RUNNER_TEMP"]).resolve(),
            "TEMP_OUTPUT_ONLY")
    require(not args.output.exists(), "OUTPUT_EXISTS")
    result = canonical(run())
    args.output.write_bytes(result)
    args.output.with_suffix(".json.sha256").write_text(f"{digest(result)}  {args.output.name}\n", encoding="ascii")
    print("V86_SYNTHETIC_REPORT_SHA256=" + digest(result))
    print("V86_SYNTHETIC_PREFLIGHT=PASS")


if __name__ == "__main__":
    main()
