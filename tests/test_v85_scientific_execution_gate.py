"""V85 guard regression tests; synthetic only, never stage real data."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import v85_execution_gate as gate
import v85_scientific_stage as stage
import v85_scientific_runner as runner

ENV={"GITHUB_ACTIONS":"true","RUNNER_ENVIRONMENT":"github-hosted",
     "GITHUB_REF":"refs/heads/main","GITHUB_SHA":"0"*40,
     "GITHUB_RUN_ID":"1","V85_REPLICA":"1"}

class GuardTests(unittest.TestCase):
    def test_start_is_not_authorization(self):
        self.assertEqual(gate.verify_start()["status"],"PUBLISHED")
        self.assertFalse(Path(gate.AUTHORIZATION).exists())
        with self.assertRaises(gate.pre.GuardError):
            gate.verify_execution_authorization()

    def test_stage_rejects_before_network(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,ENV,clear=True):
            target=Path(tmp)/"shards"
            with patch.object(stage.urllib.request,"build_opener") as network:
                with self.assertRaises(gate.pre.GuardError):
                    stage.stage(target)
                network.assert_not_called()
            self.assertFalse(target.exists())

    def test_rights_missing_or_false(self):
        base={"status":"AUTHORIZED_HOSTED_SCIENTIFIC_ONLY",
              "external_rights_cleared":True,"privacy_review_cleared":True,
              "scientific_start_authorized":True,"runtime_implementation_frozen":True,
              "training_authorized":False,"blind_authorized":False,
              "raw_data_release_authorized":False,"data_cache_authorized":False}
        for key in ("external_rights_cleared","privacy_review_cleared",
                    "scientific_start_authorized","runtime_implementation_frozen"):
            for value in (False,None,"true"):
                auth=dict(base,**{key:value})
                with self.subTest(key=key,value=value), patch.object(gate,"verify_start"), patch.object(gate.pre,"regular_bytes",return_value=json.dumps(auth).encode()):
                    with self.assertRaisesRegex(gate.pre.GuardError,"AUTHORIZATION_GATE"):
                        gate.verify_execution_authorization()
        with patch.object(gate,"verify_start"), patch.object(gate.pre,"regular_bytes",return_value=json.dumps(base).encode()):
            with self.assertRaisesRegex(gate.pre.GuardError,"EXECUTION_PIN_SET"):
                gate.verify_execution_authorization()

    def test_runner_rejects_before_compute(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,ENV,clear=True):
            out=Path(tmp)/"result.json"
            with patch.object(runner,"compute") as compute:
                with self.assertRaises(gate.pre.GuardError):
                    runner.run(Path(tmp)/"absent",out)
                compute.assert_not_called()
            self.assertFalse(out.exists())

    def test_synthetic_result_sidecar(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,dict(ENV,V85_LOCATOR_MANIFEST="synthetic"),clear=True):
            out=Path(tmp)/"result.json"
            with patch.object(gate,"verify_execution_authorization",return_value={}), patch.object(gate,"verify_design_pins"), patch.object(gate,"verify_validation_evidence",return_value={}), patch.object(runner,"compute",return_value={"SYNTHETIC":1}):
                runner.run(Path(tmp)/"absent",out)
            self.assertEqual(out.with_suffix(".json.sha256").read_bytes(),
                             (gate.pre.sha256(out.read_bytes())+"  result.json\n").encode())
            self.assertNotIn("V85_LOCATOR_MANIFEST",os.environ)

if __name__=="__main__":
    unittest.main()
