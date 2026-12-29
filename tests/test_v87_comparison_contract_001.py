"""Public synthetic tests only, with no ML runtime, datasets or checkpoints."""
from __future__ import annotations

import copy
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import v87_comparison_contract as C


def rows():
    return [
        dict(id=f"S{i+1:03d}", seed=seed, slot=slot,
             prompt=f"Synthetic prompt {slot}", output="The quick brown fox jumps.",
             tokens=[21, 22, 23, 24, 25, 26, 2], eos=True,
             utf8_valid=True, role_leak=False)
        for i, (seed, slot) in enumerate(
            (seed, slot) for seed in C.SEEDS for slot in range(C.SLOTS))
    ]


class ContractTests(unittest.TestCase):
    def setUp(self):
        # The pinned V63 pure scoring functions need only EOS_ID; stub the
        # trainer import to prohibit ML dependencies and private I/O here.
        package = types.ModuleType("mini_kuzai")
        trainer = types.ModuleType("mini_kuzai.phase03_v62_trainer")
        trainer.EOS_ID, trainer.VOCAB_SIZE = 2, 1024
        package.phase03_v62_trainer = trainer
        self.addCleanup(patch.stopall)
        patch.dict(sys.modules, {"mini_kuzai": package,
            "mini_kuzai.phase03_v62_trainer": trainer}).start()
        self.lexicon = set(C._screen().FUNCTION_WORDS) | {
            "quick", "brown", "fox", "jumps",
        }
        self.baseline, self.candidate = rows(), rows()

    def compare(self):
        return C.compare(self.baseline, self.candidate, self.lexicon)

    def test_numeric_only_positive(self):
        result = self.compare()
        self.assertEqual(result["PRIMARY_GENERATIONS"], 48)
        self.assertEqual(result["SCREEN_PASS"], 1)
        self.assertEqual(result["PAIR_BOTH_NON_SUSPECT"], 24)
        self.assertEqual(result["SEMANTIC_VALIDATION_COMPLETE"], 0)
        self.assertEqual(result["TRAINING_AUTHORIZED"], 0)
        self.assertTrue(all(type(v) is int for v in result.values()))

    def test_threshold_18_and_17(self):
        for row in self.candidate[:6]:
            row["output"] = "florp zorgg blarp snarg frob gronk"
        self.assertEqual(self.compare()["SCREEN_PASS"], 1)
        self.candidate[6]["output"] = "florp zorgg blarp snarg frob gronk"
        result = self.compare()
        self.assertEqual(result["SCREEN_PASS"], 0)
        self.assertEqual(result["COMPARISON_CONTRACT_PASS"], 1)
        self.assertEqual(result["CAND_NON_SUSPECT"], 17)
        self.assertEqual(result["PAIR_NON_SUSPECT_TO_SUSPECT"], 7)

    def test_invalid_utf8_negative_not_technical_failure(self):
        self.candidate[0]["utf8_valid"] = False
        self.candidate[0]["output"] += "\ufffd"
        result = self.compare()
        self.assertEqual(result["SCREEN_PASS"], 0)
        self.assertEqual(result["CAND_UTF8_INVALID"], 1)
        self.assertEqual(result["COMPARISON_CONTRACT_PASS"], 1)

    def test_role_leak_fails_candidate(self):
        self.candidate[0]["output"] = "USER:\nThe quick brown fox."
        self.candidate[0]["role_leak"] = True
        self.assertEqual(self.compare()["SCREEN_PASS"], 0)
        self.candidate[0]["role_leak"] = False
        with self.assertRaises(ValueError):
            self.compare()

    def test_zero_words_fails_even_one(self):
        self.candidate[0]["output"] = "???"
        result = self.compare()
        self.assertEqual(result["CAND_ZERO_WORD"], 1)
        self.assertEqual(result["SCREEN_PASS"], 0)

    def test_negative_baseline_does_not_gate_candidate(self):
        self.baseline[0]["output"] = "???"
        result = self.compare()
        self.assertEqual(result["SCREEN_PASS"], 1)
        self.assertEqual(result["PAIR_SUSPECT_TO_NON_SUSPECT"], 1)

    def test_all_four_pair_transitions(self):
        self.baseline[0]["output"] = "???"
        self.baseline[1]["output"] = "???"
        self.candidate[1]["output"] = "???"
        self.candidate[2]["output"] = "???"
        result = self.compare()
        self.assertEqual(result["PAIR_BOTH_NON_SUSPECT"], 21)
        self.assertEqual(result["PAIR_BOTH_SUSPECT"], 1)
        self.assertEqual(result["PAIR_SUSPECT_TO_NON_SUSPECT"], 1)
        self.assertEqual(result["PAIR_NON_SUSPECT_TO_SUSPECT"], 1)

    def test_missing_duplicate_reordered_and_extra_rows(self):
        original = copy.deepcopy(self.candidate)
        for bad in (original[:-1], original + [original[0]],
                    [original[1], original[0]] + original[2:],
                    [original[0], original[0]] + original[2:]):
            self.candidate = bad
            with self.assertRaises(ValueError):
                self.compare()

    def test_prompt_pair_and_seed_order(self):
        self.candidate[6]["prompt"] = "changed"
        with self.assertRaises(ValueError):
            self.compare()
        for row in self.candidate[::6]:
            row["prompt"] = "changed"
        with self.assertRaises(ValueError):
            self.compare()

    def test_invalid_schema_or_tokens(self):
        original = copy.deepcopy(self.candidate[0])
        for bad in ([], [True, 2], [1024, 2], [-1, 2], [2, 2], [1]*97):
            self.candidate[0] = dict(original, tokens=bad)
            with self.assertRaises(ValueError):
                self.compare()
        for key, bad in (("seed", True), ("slot", False), ("eos", 1),
                         ("utf8_valid", 1), ("prompt", ""), ("output", "\ud800")):
            self.candidate[0] = dict(original, **{key: bad})
            with self.assertRaises(ValueError):
                self.compare()
        self.candidate[0] = dict(original, extra="not allowed")
        with self.assertRaises(ValueError):
            self.compare()

    def test_eos_and_repetition(self):
        self.candidate[0].update(tokens=[21, 22, 23]*32, eos=False)
        result = self.compare()
        self.assertEqual(result["CAND_EOS"], 23)
        self.assertGreater(result["CAND_REPEAT3_BP"], 0)
        self.assertGreater(result["CAND_REPEAT8_BP"], 0)
        self.candidate[0]["tokens"].pop()
        with self.assertRaises(ValueError):
            self.compare()

    def test_lexicon_contract(self):
        self.lexicon = {"fox"}
        with self.assertRaises(ValueError):
            self.compare()

    def test_historical_blob_pin(self):
        with patch.object(C, "SCREEN_BLOB", "0"*40):
            with self.assertRaises(RuntimeError):
                self.compare()


if __name__ == "__main__":
    unittest.main()
