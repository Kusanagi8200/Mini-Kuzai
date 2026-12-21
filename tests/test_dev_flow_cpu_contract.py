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

if __name__ == "__main__":
    unittest.main()
