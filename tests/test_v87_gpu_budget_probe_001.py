"""Public CPU-only contracts; no CUDA, real data, service or checkpoint access."""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import v87_gpu_budget_probe as P


class ProbeTests(unittest.TestCase):
    def test_reference_pins(self):
        for rel, sha in P.PINS.items():
            self.assertEqual(P.git("hash-object", "--no-filters", "--", str(P.ROOT / rel)), sha)

    def test_manifest_length_derived_without_raw_prompt(self):
        payload = {"schema": "v87-a-private-input-manifest-001",
                   "scientific_execution_authorized": False,
                   "recipe": {"maximum_new_tokens": 96, "generations_per_checkpoint": 24, "context": 2048},
                   "inputs": {"prompt_lengths": [11, 12, 13, 14, 15, 16]}}
        self.assertEqual(P.inference_length(payload), 112)
        payload["inputs"]["prompt_lengths"][1] = 1952
        with self.assertRaises(P.ProbeError):
            P.inference_length(payload)
        payload["inputs"]["prompt_lengths"][1] = False
        with self.assertRaises(P.ProbeError):
            P.inference_length(payload)

    def test_gpu_parse(self):
        self.assertEqual(P.parse_gpu("0, 8151, 8090, 61, 0"), (8151, 8090, 61, 0))
        for bad in ("0, 8151, 8090, 9000, 0", "0, 8151, 8090, 61, 101",
                    "0, 8151, 8090, 61, 0\n1, 8151, 0, 8151, 0"):
            with self.assertRaises(P.ProbeError):
                P.parse_gpu(bad)

    def test_worker_numeric_contract(self):
        result = {"init_alloc_mib": 5, "peak_alloc_mib": 180, "peak_reserved_mib": 220,
                  "synthetic_optimizer_steps": 2}
        self.assertEqual(P.validate_worker(json.dumps(result), "TRAIN"), result)
        with self.assertRaises(P.ProbeError):
            P.validate_worker(json.dumps(result), "INFER")
        result["peak_alloc_mib"] = 221
        with self.assertRaises(P.ProbeError):
            P.validate_worker(json.dumps(result), "TRAIN")

    def test_guard_rejects_busy_device(self):
        with patch.object(P, "cmd", return_value="connection"):
            with self.assertRaises(P.ProbeError):
                P.idle(1)
        with patch.object(P, "cmd", return_value=""), patch.object(P, "gpu", return_value=(8151, 8000, 151, 1)):
            with self.assertRaises(P.ProbeError):
                P.idle(1)

    def test_non_fhc2_root_rejected(self):
        with patch.object(P.socket, "gethostname", return_value="ci-runner"):
            with self.assertRaises(P.ProbeError):
                P.host_check()

    def test_restoration_after_failure(self):
        status = {"service": True}
        def cmd(*args, **kwargs):
            if args[:2] == ("systemctl", "stop"):
                status["service"] = False
            return ""
        def active(name):
            return status["service"] if name == P.SERVICE else True
        def pid(name):
            return (3 if status["service"] else 0) if name == P.SERVICE else 4
        def restore(expected):
            self.assertEqual(expected, ["synthetic-model"])
            status["service"] = True
            return True
        with contextlib.ExitStack() as stack:
            for name, cfg in {
                "host_check": {}, "verify_repo": {}, "read_length": {"return_value": 128},
                "no_training": {}, "active": {"side_effect": active}, "pid": {"side_effect": pid},
                "models": {"return_value": ["synthetic-model"]}, "idle": {},
                "gpu": {"return_value": (8151, 8090, 61, 0)}, "cmd": {"side_effect": cmd},
                "wait_gpu_release": {}, "lane_probe": {"side_effect": P.ProbeError("SYNTHETIC_FAILURE")},
                "restoration": {"side_effect": restore},
            }.items():
                stack.enter_context(patch.object(P, name, **cfg))
            stack.enter_context(patch.object(P.signal, "signal"))
            output = stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            self.assertEqual(P.main(), 1)
            self.assertIn("EXTENSA_RESTORED=1", output.getvalue())
            self.assertIn("STEP_STATUS=FAIL", output.getvalue())
            self.assertTrue(status["service"])
            P.restoration.assert_called_once()

    def test_restoration_not_attempted_on_preflight_failure(self):
        with patch.object(P, "host_check", side_effect=P.ProbeError("HOST")), \
             patch.object(P, "restoration") as restore, patch.object(P.signal, "signal"), \
             contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(P.main(), 1)
            self.assertIn("EXTENSA_STOP_ATTEMPTED=0", output.getvalue())
            restore.assert_not_called()


if __name__ == "__main__":
    unittest.main()
