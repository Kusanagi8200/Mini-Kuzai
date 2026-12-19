"""Synthetic exact equivalence with two pinned historical trainer functions."""

import ast
import tempfile
import unittest
from pathlib import Path

from tools import v85_cpu_adapter as adapter


def historical_reference():
    # Parse only; never import the trainer or initialize its runtime.
    adapter.source_manifest()
    path = adapter.ROOT / "mini_kuzai/phase03_v62_trainer.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    wanted = {"encode_messages", "_segment_messages"}
    nodes = [node for node in tree.body
             if isinstance(node, ast.FunctionDef) and node.name in wanted]
    if len(nodes) != 2 or {node.name for node in nodes} != wanted:
        raise RuntimeError("Historical reference functions not unique")
    conv, seg, _ = adapter.modules()
    scope = {"CONV": conv, "SEG": seg, "BOS_ID": 1, "EOS_ID": 2,
             "CONTEXT_LENGTH": 2048}
    # These two exact pinned functions are reviewed and use only the scope above.
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), scope)
    return scope["_segment_messages"]


class AdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tokenizer = adapter.synthetic_tokenizer()
        cls.reference = staticmethod(historical_reference())

    def test_exact_historical_equivalence(self):
        for name, messages in adapter.fixtures().items():
            with self.subTest(fixture=name):
                actual = adapter.encode_segments(self.tokenizer, messages)
                reference = self.reference(self.tokenizer, messages)
                self.assertEqual([(r["segment_index"], r["token_ids"]) for r in actual],
                                 reference)

    def test_boundaries_and_lossless_serialization(self):
        conv, _, _ = adapter.modules()
        for name, messages in adapter.fixtures().items():
            with self.subTest(fixture=name):
                records = adapter.encode_segments(self.tokenizer, messages)
                cursor = 0
                for index, record in enumerate(records):
                    self.assertEqual(record["segment_index"], index)
                    self.assertEqual(record["pair_start"], cursor)
                    self.assertGreater(record["pair_end"], cursor)
                    cursor = record["pair_end"]
                    ids = record["token_ids"]
                    self.assertLessEqual(len(ids), 2048)
                    self.assertEqual((ids[0], ids[-1]), (1, 2))
                    subset = messages[2 * record["pair_start"]:2 * cursor]
                    self.assertEqual(self.tokenizer.decode(ids[1:-1]),
                                     conv.serialize_messages(subset))
                self.assertEqual(cursor, len(messages) // 2)

    def test_exact_context_and_greedy_packing(self):
        fixtures = adapter.fixtures()
        exact = adapter.encode_segments(self.tokenizer, fixtures["exact_context"])
        self.assertEqual(len(exact), 1)
        self.assertEqual(len(exact[0]["token_ids"]), 2048)
        multi = adapter.encode_segments(self.tokenizer, fixtures["multiple_segments"])
        self.assertEqual([(r["pair_start"], r["pair_end"]) for r in multi],
                         [(0, 1), (1, 2), (2, 3)])
        short = adapter.encode_segments(self.tokenizer, fixtures["multiple_pairs"])
        self.assertEqual([(r["pair_start"], r["pair_end"]) for r in short], [(0, 3)])

    def test_independent_known_ids(self):
        # Independent literal serializer and closed-form byte/merge expectations.
        ids = adapter.encode_segments(self.tokenizer,
                                      adapter.pair("abc", "ab"))[0]["token_ids"]
        expected = ([1] + [n + 3 for n in b"USER:\n"] + [260]
                    + [n + 3 for n in b"\n\nMINI-KUZAI:\n"] + [259, 2])
        self.assertEqual(ids, expected)

    def test_invalid_inputs_rejected_by_both(self):
        valid = adapter.pair("a", "b")
        for messages in [[], valid[:1], list(reversed(valid)),
                         adapter.pair(" ", "a"), adapter.pair(5, "a")]:
            with self.subTest(messages=messages):
                with self.assertRaises(ValueError):
                    adapter.encode_segments(self.tokenizer, messages)
                with self.assertRaises(ValueError):
                    self.reference(self.tokenizer, messages)

    def test_oversized_pair_rejected(self):
        _, seg, _ = adapter.modules()
        messages = adapter.pair("x" * 2026, "y")
        for encode in (adapter.encode_segments, self.reference):
            with self.assertRaises(seg.OversizedPairError) as error:
                encode(self.tokenizer, messages)
            self.assertEqual(error.exception.token_count, 2049)

    def test_repeat_and_cache(self):
        self.assertEqual(adapter.canonical(adapter.expected_payload()),
                         adapter.canonical(adapter.expected_payload()))
        self.assertEqual(adapter.cache_key(), adapter.cache_key())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cache.json"
            adapter.build_cache(path)
            self.assertEqual(adapter.verify_cache(path), adapter.sha256(path.read_bytes()))
            with self.assertRaises(RuntimeError):
                adapter.build_cache(path)
            path.write_bytes(path.read_bytes() + b"\n")
            with self.assertRaises(RuntimeError):
                adapter.verify_cache(path)

    def test_missing_and_symlink_cache_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cache.json"
            with self.assertRaises(RuntimeError):
                adapter.verify_cache(path)
            target = Path(directory) / "target.json"
            adapter.build_cache(target)
            path.symlink_to(target)
            with self.assertRaises(RuntimeError):
                adapter.verify_cache(path)


if __name__ == "__main__":
    unittest.main()
