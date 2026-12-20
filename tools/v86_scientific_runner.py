#!/usr/bin/env python3
"""V86 gated controlled-corpus read-only preparation comparison. No trainer import."""
from __future__ import annotations

import argparse
import itertools
import json
import os
from pathlib import Path
import platform
import sys
from types import SimpleNamespace

from tools import v86_scientific_gate as gate
from tools import v86_controlled_cpu_preflight as pre

CONTEXT = 2048
EXPECTED = {
    "train": {"records": 107, "groups": 29, "segments": 107, "exposure": 24539,
              "lexical": 24325, "predicted": 24432},
    "validation": {"records": 36, "groups": 18, "segments": 36, "exposure": 9242,
                   "lexical": 9170, "predicted": 9206},
}
FLAGS = {"TRAINING_AUTHORIZED": 0, "TRAINING_STARTED": 0, "BLIND_ACCESS": 0,
         "CHECKPOINT_ACCESS": 0, "EXTERNAL_POOL_ACCESS": 0, "RAW_DATA_PUBLISHED": 0}


class IndependentFrozen:
    def __init__(self, value):
        gate.require(value["family"] == "byte_bpe_whitespace" and value["pretokenizer"] == "whitespace"
                     and value["special_tokens"] == {"<pad>": 0, "<bos>": 1, "<eos>": 2}
                     and value["byte_offset"] == 3 and value["base_vocab_size"] == 259, "TOKENIZER_FORMAT")
        self.table = {n + 3: bytes([n]) for n in range(256)}
        self.rules = []
        seen = set()
        for rule in value["merges"]:
            left, right, new = (rule[k] for k in ("left_id", "right_id", "new_id"))
            gate.require(all(type(i) is int for i in (left, right, new)) and
                         new == len(self.table) + 3 and left in self.table and right in self.table and
                         (left, right) not in seen, "TOKENIZER_RULE")
            seen.add((left, right))
            self.rules.append((left, right, new))
            self.table[new] = self.table[left] + self.table[right]
        gate.require(value["vocab_size"] == len(self.table) + 3, "TOKENIZER_VOCAB")

    def encode(self, text):
        output = [1]
        for _, grp in itertools.groupby(text, key=str.isspace):
            ids = [b + 3 for b in "".join(grp).encode("utf-8")]
            for left, right, new in self.rules:
                if left not in ids or right not in ids:
                    continue
                pos = 0
                while pos < len(ids) - 1:
                    if ids[pos:pos + 2] == [left, right]:
                        ids[pos:pos + 2] = [new]
                    pos += 1
            output.extend(ids)
        return output + [2]

    def decode(self, ids):
        gate.require(ids[0] == 1 and ids[-1] == 2, "BOS_EOS")
        return b"".join(self.table[i] for i in ids[1:-1]).decode("utf-8")


def read_entries(root, entries):
    """Only invoked after production gate; tests use an isolated invented tree."""
    expected = {e["path"] for e in entries}
    present = set()
    for folder, dirs, files in os.walk(root / "data"):
        for n in dirs + files:
            gate.require(not (Path(folder) / n).is_symlink(), "DATA_SYMLINK")
        for n in files:
            present.add((Path(folder) / n).relative_to(root).as_posix())
    gate.require(present == expected and len(entries) == len(expected), "DATA_SCOPE")
    values, manifest = [], []
    for e in entries:  # Frozen manifest order, not filesystem order.
        raw = gate.read_regular(root, e["path"], maximum=16 * 1024 * 1024)
        sha = gate.sha(raw)
        gate.require(gate.blob(raw) == e["git_blob_sha"] and
                     ("sha256" not in e or sha == e["sha256"]), "DATA_INTEGRITY")
        values.append((e, raw))
        manifest.append({"path": e["path"], "sha256": sha})
    return values, gate.sha(gate.canonical(manifest))


def parse_entries(values):
    rows = {"train": [], "validation": []}
    tokenizer_value = None
    for entry, raw in values:
        split = entry["split"]
        if split == "tokenizer":
            gate.require(tokenizer_value is None, "TOKENIZER_DUPLICATE")
            tokenizer_value = json.loads(raw)
            continue
        batch = [json.loads(line) for line in raw.splitlines() if line.strip()]
        gate.require(len(batch) == entry["records"], "FILE_RECORD_COUNT")
        groups = set()
        for row in batch:
            gate.require(row["split"] == split and isinstance(row["id"], str) and row["id"] and
                         isinstance(row["group_id"], str) and row["group_id"], "ROW_IDENTITY")
            groups.add(row["group_id"])
            rows[split].append((row["id"], row["group_id"], row["messages"]))
        if split == "validation":
            gate.require(len(groups) == 1, "VALIDATION_FILE_GROUP")
    gate.require(tokenizer_value is not None, "TOKENIZER_ABSENT")
    return rows, tokenizer_value


def compare(rows, value, torch, conv, seg, tok, expected_vocab):
    historical = tok.ByteBPETokenizer.from_dict(value)
    independent = IndependentFrozen(value)
    gate.require(historical.vocab_size == expected_vocab == len(independent.table) + 3, "VOCAB_IDENTITY")
    ref = pre.reference(conv, seg, torch)
    pre.guard_splits(rows)
    texts = {"train": set(), "validation": set()}
    total = {}
    train, index = [], {}
    for split in ("train", "validation"):
        records = rows[split]
        sums = {"records": len(records), "groups": len({r[1] for r in records}), "segments": 0,
                "exposure": 0, "lexical": 0, "predicted": 0}
        for source_id, _, messages in records:
            text = "\n\n".join(pre.sections(messages))
            gate.require(text == conv.serialize_messages(messages), "LITERAL_SERIALIZATION")
            texts[split].add(text)
            packed = pre.pack(messages, independent)
            actual = seg.segment_messages(messages, serialize_messages=conv.serialize_messages,
                                          validate_messages=conv.validate_messages,
                                          count_text=lambda t: len(historical.encode(t)),
                                          context_length=CONTEXT)
            pinned = ref["_segment_messages"](historical, messages)
            gate.require(len(packed) == len(actual) == len(pinned), "SEGMENT_COUNT")
            cursor = 0
            for number, (a, b, ids) in enumerate(packed):
                item = actual[number]
                segment_messages = messages[a * 2:b * 2]
                raw = "\n\n".join(pre.sections(segment_messages))
                gate.require(a == cursor and b > a and
                             (item.segment_index, item.pair_start, item.pair_end, item.token_count) ==
                             (number, a, b, len(ids)) and list(item.messages) == segment_messages,
                             "SEGMENT_ORDER")
                gate.require(pinned[number] == (number, ids) and
                             historical.encode(raw, add_bos=True, add_eos=True) == ids and
                             2 <= len(ids) <= CONTEXT and ids[0] == 1 and ids[-1] == 2 and
                             all(3 <= i < expected_vocab for i in ids[1:-1]), "ORDERED_TOKEN_PARITY")
                gate.require(independent.decode(ids) == raw == historical.decode(ids), "LOSSLESS_DECODE")
                sums["segments"] += 1
                sums["exposure"] += len(ids)
                sums["lexical"] += len(ids) - 2
                sums["predicted"] += len(ids) - 1
                cursor = b
                if split == "train":
                    positions = pre.offsets(segment_messages, ids, independent)
                    gate.require(positions == ref["_intermediate_boundary_indices"](historical, segment_messages, ids),
                                 "BOUNDARY_INDEX_PARITY")
                    key = ("CONTROLLED_TRAIN", source_id, number)
                    gate.require(key not in index, "BOUNDARY_DUPLICATE")
                    index[key] = positions
                    train.append(SimpleNamespace(stream=key[0], source_id=key[1], segment_index=number,
                                                 exposure_tokens=len(ids), token_ids=ids))
            gate.require(cursor == len(messages) // 2, "PAIR_COVERAGE")
        total[split] = sums
    gate.require(not texts["train"] & texts["validation"], "CROSS_SPLIT_TEXT")
    gate.require(bool(train), "EMPTY_TRAIN")
    batches = {}
    for size in (1, 8):
        result = {"exposure": 0, "predicted": 0, "terminal": 0, "intermediate": 0,
                  "batches": 0, "array_mismatches": 0}
        for start in range(0, len(train), size):
            batch = train[start:start + size]
            rows_, terminals, intermediates = pre.masks(batch, index)
            rb, exposure, predicted = ref["pad_batch"](batch, torch.device("cpu"))
            rt, ri = ref["build_boundary_masks"](batch, rb, index)
            gate.require(rb.tolist() == rows_ and rt.tolist() == terminals and ri.tolist() == intermediates,
                         "FULL_ARRAY_PARITY")
            gate.require(exposure == sum(len(r.token_ids) for r in batch) and
                         predicted == exposure - len(batch), "EXPOSURE_PARITY")
            result["exposure"] += exposure
            result["predicted"] += predicted
            result["terminal"] += sum(sum(row) for row in terminals)
            result["intermediate"] += sum(sum(row) for row in intermediates)
            result["batches"] += 1
        batches[f"batch_{size}"] = result
    gate.require({k: v for k, v in batches["batch_1"].items() if k != "batches"} ==
                 {k: v for k, v in batches["batch_8"].items() if k != "batches"}, "SCHEDULE_PARITY")
    gate.require(batches["batch_1"]["terminal"] == total["train"]["segments"] and
                 batches["batch_1"]["exposure"] == total["train"]["exposure"] and
                 batches["batch_1"]["predicted"] == total["train"]["predicted"], "MASK_COUNT_PARITY")
    return total, batches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    gate.require(os.environ.get("V86_REPLICA") in {"1", "2"}, "REPLICA_ID")
    gate.require(not args.output.exists() and args.output.resolve().parent ==
                 Path(os.environ["RUNNER_TEMP"]).resolve(), "TEMP_OUTPUT_ONLY")
    # Repeat authorization before any input bytes, even if the workflow gate passed.
    scope, freeze_sha, permit_sha = gate.authorize(allow_data=True)
    import torch
    from mini_kuzai import phase03_conversation as conv
    from mini_kuzai import phase03_segmentation as seg
    from mini_kuzai import tokenizer_v56 as tok
    gate.require(sys.version_info[:2] == (3, 12) and platform.machine() == "x86_64" and
                 torch.__version__ == "2.6.0+cpu" and torch.version.cuda is None and
                 not torch.cuda.is_available(), "CPU_RUNTIME")
    torch.set_num_threads(1)
    values, input_sha = read_entries(gate.ROOT, scope["data_files"])
    rows, tokenizer = parse_entries(values)
    totals, batches = compare(rows, tokenizer, torch, conv, seg, tok, 1024)
    gate.require(totals == EXPECTED, "CONTROLLED_REFERENCE_COUNTS")
    # Do not publish rows, per-file or per-row identities, tokens, arrays, or offsets.
    report = {"schema_version": 1, "step_id": "V86-CONTROLLED-SCIENTIFIC-EXECUTION-001",
              "scope": gate.SCOPE, "status": "CONTROLLED_REFERENCE_PARITY_PASS",
              "source_commit": os.environ["GITHUB_SHA"], "freeze_sha256": freeze_sha,
              "permit_sha256": permit_sha, "input_manifest_sha256": input_sha,
              "replica": int(os.environ["V86_REPLICA"]), "run_id": int(os.environ["GITHUB_RUN_ID"]),
              "run_attempt": 1, "runtime": {"python": platform.python_version(),
              "torch": torch.__version__, "machine": platform.machine(), "cuda": False},
              "metrics": {**totals, **batches, "file_blob_matches": 38, "frozen_sha256_matches": 20,
                          "input_sha256_calculated": 38, "split_disjoint_pass": 1,
                          "source_pin_pass": 1, "array_parity_pass": 1, **FLAGS}}
    gate.authorize(allow_data=True)
    raw = gate.canonical(report)
    args.output.write_bytes(raw)
    args.output.with_suffix(".json.sha256").write_text(f"{gate.sha(raw)}  {args.output.name}\n", encoding="ascii")
    print("V86_CONTROLLED_REPORT_SHA256=" + gate.sha(raw))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Do not emit exception details, data, tokens, paths or row IDs.
        print("V86_CONTROLLED_EXECUTION=FAIL")
        print("V86_ERROR_TYPE=" + type(exc).__name__)
        sys.exit(1)
