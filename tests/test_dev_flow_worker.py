import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import dev_flow_worker as D


class DevFlowRequestTests(unittest.TestCase):
    def test_start_request(self):
        payload = {
            "schema_version": 1,
            "command": "START-DEV-FLOW",
            "step": "V74",
        }
        parsed = D.validate_request_payload(payload, "V74-start.json")
        self.assertEqual(parsed["action"], "start")
        self.assertIsNone(parsed["report"])

    def test_final_request(self):
        payload = {
            "schema_version": 1,
            "command": "FINAL-DEV-FLOW",
            "step": "V74",
            "report": (
                "reports/assistant-results/history/"
                "PHASE03-SMOLTALK-V74-TEST-001.json"
            ),
        }
        parsed = D.validate_request_payload(payload, "V74-final.json")
        self.assertEqual(parsed["action"], "close")

    def test_wrong_command_is_rejected(self):
        with self.assertRaises(D.DevFlowError):
            D.validate_request_payload(
                {
                    "schema_version": 1,
                    "command": "START",
                    "step": "V74",
                },
                "V74-start.json",
            )

    def test_unsafe_report_is_rejected(self):
        with self.assertRaises(D.DevFlowError):
            D.validate_request_payload(
                {
                    "schema_version": 1,
                    "command": "FINAL-DEV-FLOW",
                    "step": "V74",
                    "report": "../../secret.json",
                },
                "V74-final.json",
            )

    def test_filename_must_match_step(self):
        with self.assertRaises(D.DevFlowError):
            D.validate_request_payload(
                {
                    "schema_version": 1,
                    "command": "START-DEV-FLOW",
                    "step": "V75",
                },
                "V74-start.json",
            )


if __name__ == "__main__":
    unittest.main()


class ExactRequestBytesTests(unittest.TestCase):
    def test_exact_bytes_and_rejections(self):
        import hashlib
        import tempfile
        from unittest.mock import patch
        raw = b'{"schema_version":1,"command":"START-DEV-FLOW","step":"V999"}\r\n'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "V999-start.json"
            path.write_bytes(raw)
            with patch.object(D, "ROOT", root), patch.object(D.subprocess, "check_output", return_value=raw):
                request, digest = D.load_committed_request(path)
                self.assertEqual(request["step"], "V999")
                self.assertEqual(digest, hashlib.sha256(raw).hexdigest())
                path.write_bytes(raw.replace(b"\r\n", b"\n"))
                with self.assertRaises(D.DevFlowError):
                    D.load_committed_request(path)
            for invalid in (raw.replace(b'"schema_version":1', b'"schema_version":true'),
                            raw.replace(b'"schema_version":1', b'"schema_version":1,"schema_version":1')):
                path.write_bytes(invalid)
                with patch.object(D, "ROOT", root), patch.object(D.subprocess, "check_output", return_value=invalid):
                    with self.assertRaises(D.DevFlowError):
                        D.load_committed_request(path)
