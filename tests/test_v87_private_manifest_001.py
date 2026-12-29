"""Public synthetic qualification; no real corpus, GPU, private run or Torch."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import v87_private_manifest as M


class ManifestTests(unittest.TestCase):
    def test_frozen_recipe(self):
        self.assertEqual(M.RECIPE["seeds"], [6301, 6303, 6305, 6308])
        self.assertEqual(len(M.RECIPE["prompt_ids"]), 6)
        self.assertEqual(M.RECIPE["primary_generations"], 48)
        self.assertEqual(M.RECIPE["generations_per_checkpoint"], 24)
        self.assertEqual(M.RECIPE["maximum_new_tokens"], 96)
        self.assertEqual((M.RECIPE["temperature"], M.RECIPE["top_k"], M.RECIPE["top_p"]), (.8, 40, .9))
        self.assertEqual(len(M.PINS), 35)

    def test_pins_match_git(self):
        for path, sha in M.PINS.items():
            self.assertEqual(M.git("hash-object", "--no-filters", "--", str(M.ROOT/path)), sha)

    def test_hash_and_reject_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"file"
            path.write_bytes(b"synthetic")
            first = M.sha256_file(path)
            self.assertEqual(first, M.sha256_file(path))
            path.write_bytes(b"changed")
            self.assertNotEqual(first, M.sha256_file(path))
            link = Path(temp)/"link"
            link.symlink_to(path)
            with self.assertRaises(RuntimeError):
                M.sha256_file(link)

    def test_private_freeze_exclusive_idempotent(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)/"private"
            payload = {"synthetic": True}
            M.freeze(directory, payload)
            manifest = directory/"INPUT-MANIFEST-001.json"
            self.assertEqual(json.loads(manifest.read_text()), payload)
            self.assertEqual(directory.stat().st_mode & 0o777, 0o700)
            self.assertEqual(manifest.stat().st_mode & 0o777, 0o600)
            M.freeze(directory, payload)
            with self.assertRaises(RuntimeError):
                M.freeze(directory, {"synthetic": False})
            self.assertEqual(json.loads(manifest.read_text()), payload)

    def test_unsafe_directory_and_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)/"private"
            directory.mkdir(mode=0o755)
            with self.assertRaises(RuntimeError):
                M.freeze(directory, {})
            directory.chmod(0o700)
            path = directory/"INPUT-MANIFEST-001.json"
            other = Path(temp)/"other"
            other.write_text("{}")
            path.symlink_to(other)
            with self.assertRaises(RuntimeError):
                M.freeze(directory, {})
            self.assertEqual(other.read_text(), "{}")

    def test_gpu_observation_not_qualification(self):
        with patch.object(M, "command", return_value="0, 8151, 507"):
            total, free = M.gpu_snapshot()
            self.assertEqual((total, free), (8151, 507))
            self.assertLess(free, M.MIN_FREE_MIB)
        with patch.object(M, "command", return_value="0, 8151, 9000"):
            with self.assertRaises(RuntimeError):
                M.gpu_snapshot()
        with patch.object(M, "command", return_value="0, 8151, 507\n1, 8151, 6000"):
            with self.assertRaises(RuntimeError):
                M.gpu_snapshot()

    def test_known_paths_only(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(M, "RUN", Path(temp)):
            for name in ("checkpoint-cycle-02.pt", "checkpoint-last.pt"):
                (M.RUN/name).write_bytes(name.encode())
            self.assertEqual(len(M.checkpoint_hashes()), 2)
            (M.RUN/"checkpoint-last.pt").write_bytes(b"checkpoint-cycle-02.pt")
            with self.assertRaises(RuntimeError):
                M.checkpoint_hashes()

    def test_real_main_rejects_non_fhc2(self):
        with patch.object(M.socket, "gethostname", return_value="synthetic-ci"):
            with self.assertRaises(RuntimeError):
                M.main()

if __name__ == "__main__":
    unittest.main()
