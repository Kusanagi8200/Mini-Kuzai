"""Offline technical contract tests. No worker execution or network."""
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("dev_flow_worker", Path(__file__).resolve().parents[1] / "tools/dev_flow_worker.py")
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)

class DevFlowContract(unittest.TestCase):
    def test_start(self):
        request = dict(schema_version=1, command="START-DEV-FLOW", step="V999")
        self.assertEqual(worker.validate_request_payload(request,"V999-start.json")["action"],"start")
        for extra in ("training","blind_access","publish"):
            with self.assertRaises(worker.DevFlowError):
                worker.validate_request_payload(dict(request, **{extra:True}),"V999-start.json")
        with self.assertRaises(worker.DevFlowError):
            worker.validate_request_payload(request,"V998-start.json")

    def test_final(self):
        request = dict(schema_version=1, command="FINAL-DEV-FLOW", step="V999",
                       report="reports/assistant-results/history/PHASE03-SMOLTALK-V999-TEST.json")
        self.assertEqual(worker.validate_request_payload(request,"V999-final.json")["action"],"close")
        for report in ("../secret.json","reports/assistant-results/history/../PHASE03-SMOLTALK-V999-TEST.json"):
            with self.assertRaises(worker.DevFlowError):
                worker.validate_request_payload(dict(request,report=report),"V999-final.json")

    def test_no_pending_no_publication(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as root:
            with patch.object(worker,"REQUEST_DIR",Path(root)/"absent"), patch.object(worker,"invoke_publisher") as publisher:
                self.assertEqual(worker.pending_requests(),[])
                publisher.assert_not_called()

    def test_start_gate_blocks_publisher(self):
        request = dict(command="START-DEV-FLOW", step="V999", action="start", report=None)
        with patch.object(worker,"git",return_value="a"*40), \
             patch.object(worker,"load_committed_request",return_value=(request,"b"*64)), \
             patch.object(worker,"require_start_gate",side_effect=worker.DevFlowError("denied")) as gate, \
             patch.object(worker,"invoke_publisher") as publisher:
            with self.assertRaises(worker.DevFlowError):
                worker.process_one(Path("V999-start.json"),True)
            gate.assert_called_once_with(request,"b"*64,"a"*40)
            publisher.assert_not_called()

    def test_dry_run_does_not_invoke_gate(self):
        request = dict(command="START-DEV-FLOW", step="V999", action="start", report=None)
        with patch.object(worker,"git",return_value="a"*40), \
             patch.object(worker,"load_committed_request",return_value=(request,"b"*64)), \
             patch.object(worker,"require_start_gate") as gate, \
             patch.object(worker,"invoke_publisher",return_value=("",None)):
            worker.process_one(Path("V999-start.json"),False)
            gate.assert_not_called()

    def test_exact_request_bytes(self):
        import hashlib
        from tempfile import TemporaryDirectory
        raw = b'{"schema_version":1,"command":"START-DEV-FLOW","step":"V999"}\r\n'
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "V999-start.json"
            path.write_bytes(raw)
            with patch.object(worker,"ROOT",root), patch.object(worker.subprocess,"check_output",return_value=raw):
                request, digest = worker.load_committed_request(path)
                self.assertEqual(request["step"],"V999")
                self.assertEqual(digest,hashlib.sha256(raw).hexdigest())
                path.write_bytes(raw.replace(b"\r\n",b"\n"))
                with self.assertRaises(worker.DevFlowError):
                    worker.load_committed_request(path)
            for invalid in (raw.replace(b'"schema_version":1',b'"schema_version":true'),
                            raw.replace(b'"schema_version":1',b'"schema_version":1,"schema_version":1')):
                path.write_bytes(invalid)
                with patch.object(worker,"ROOT",root), patch.object(worker.subprocess,"check_output",return_value=invalid):
                    with self.assertRaises(worker.DevFlowError):
                        worker.load_committed_request(path)

    def test_final_gate_blocks_publisher(self):
        request = dict(command="FINAL-DEV-FLOW", step="V999", action="close",
                       report="reports/assistant-results/history/PHASE03-SMOLTALK-V999-TEST.json")
        with patch.object(worker,"git",return_value="a"*40), \
             patch.object(worker,"load_committed_request",return_value=(request,"b"*64)), \
             patch.object(worker,"ensure_final_has_start_receipt"), \
             patch.object(worker,"require_final_gate",side_effect=worker.DevFlowError("denied")) as gate, \
             patch.object(worker,"require_start_gate") as start, \
             patch.object(worker,"invoke_publisher") as publisher:
            with self.assertRaises(worker.DevFlowError):
                worker.process_one(Path("V999-final.json"),True)
            gate.assert_called_once_with(request,"b"*64,"a"*40)
            start.assert_not_called()
            publisher.assert_not_called()

    def test_final_dry_run_never_requires_authorization(self):
        request = dict(command="FINAL-DEV-FLOW", step="V999", action="close", report="test")
        with patch.object(worker,"git",return_value="a"*40), \
             patch.object(worker,"load_committed_request",return_value=(request,"b"*64)), \
             patch.object(worker,"ensure_final_has_start_receipt"), \
             patch.object(worker,"require_final_gate") as gate, \
             patch.object(worker,"invoke_publisher",return_value=("",None)) as publisher:
            worker.process_one(Path("V999-final.json"),False)
            gate.assert_not_called()
            publisher.assert_called_once_with(request,False)

    def test_synthetic_authorized_start_and_final_reach_only_mock_publisher(self):
        for action,command in (("start","START-DEV-FLOW"),("close","FINAL-DEV-FLOW")):
            request = dict(command=command,step="V999",action=action,report=None)
            events = []
            with patch.object(worker,"git",return_value="a"*40), \
                 patch.object(worker,"load_committed_request",return_value=(request,"b"*64)), \
                 patch.object(worker,"ensure_final_has_start_receipt"), \
                 patch.object(worker,"require_start_gate",side_effect=lambda *a:events.append("start")), \
                 patch.object(worker,"require_final_gate",side_effect=lambda *a:events.append("close")), \
                 patch.object(worker,"invoke_publisher",side_effect=lambda *a:(events.append("publisher") or "", "fixture")), \
                 patch.object(worker,"write_receipt",return_value=worker.ROOT/"fixture.json") as receipt, \
                 patch.object(worker,"commit_receipt",return_value="c"*40):
                worker.process_one(Path("fixture.json"),True)
                self.assertEqual(events,[action,"publisher"])
                receipt.assert_called_once()


if __name__ == "__main__":
    unittest.main()
