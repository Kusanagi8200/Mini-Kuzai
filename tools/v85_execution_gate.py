"""Read-only validation evidence verification; does not authorize execution."""
import json
import re
from tools import v85_controlled_cpu_preflight as pre

PINS = {
    "data/phase-03/manifests/validation-batch-b01-v0.2-freeze-declaration.json": "6fcf2d091846db3cbdad9fbda0a3c0f026f1fe95",
    "data/phase-03/manifests/validation-batch-b02-v0.3-freeze-declaration.json": "883ea5cd83b7764b26087ba49781f478ada4c6db",
    "data/phase-03/manifests/validation-batch-b03-v0.1-freeze-declaration.json": "52c8ad713ebbd4e109bc43044d226ecb82355aa0",
    "data/phase-03/manifests/validation-batch-b04-v0.1-freeze-declaration.json": "5537c19311aa988985a3e73167bb9dce0d923c7b",
    "data/phase-03/manifests/validation-batch-b05-v0.1-freeze-declaration.json": "697c64a50c1ff776d3f5a40a69b67d5517121687",
    "data/phase-03/manifests/validation-batch-b06-v0.1-freeze-declaration.json": "e7e384232bc891dd86f786d840192404d424074c",
    "data/phase-03/manifests/validation-batch-b07-v0.2-freeze-declaration.json": "d55cd39162caf516350100400172d1e99cea6349",
    "data/phase-03/manifests/validation-batch-b08-v0.1-freeze-declaration.json": "9dc8f6a64c45be1eb694fc07a48d39eb7afd8ea8",
    "data/phase-03/manifests/validation-batch-b09-v0.1-freeze-declaration.json": "cbfc145f07be96e3769e99e9f5f0bc14e7cedba1",
    "data/phase-03/manifests/validation-batch-b10-v0.1-freeze-declaration.json": "974afb658b8d4e8c77d3e7305d43b1c0177570b2",
    "data/phase-03/manifests/validation-batch-b11-v0.1-freeze-declaration.json": "9f7bb5a8638de04ecf33addb8822776e4772cc92",
    "data/phase-03/manifests/validation-batch-b12-v0.1-freeze-declaration.json": "e5a8f2987a53da94cc3cb8b40abcc1657b47094c",
    "data/phase-03/manifests/validation-batch-b13-v0.1-freeze-declaration.json": "7b7ea3523bdf2043b3daa4f0cb1dfa557512e38d",
    "data/phase-03/manifests/validation-batch-b14-v0.1-freeze-declaration.json": "2d51b01395121d55a6d3e67f6f9740fbfb90068a",
    "data/phase-03/manifests/validation-batch-b15-v0.1-freeze-declaration.json": "519c6291b870e3fcbd58f7bfb1a5cc6e814b0dad",
    "data/phase-03/manifests/validation-batch-b16-v0.1-freeze-declaration.json": "96f6583dad63c1e066360509bb602a414e4b0a79",
    "data/phase-03/manifests/validation-batch-b17-v0.1-freeze-declaration.json": "83cb6838b6bf6c664ab9052e7045bbeb4840f19b",
    "data/phase-03/manifests/validation-batch-b18-v0.1-freeze-declaration.json": "4cf5fa934be09286859e9f4ba83fa7cdaeaa2031",
    "data/phase-03/manifests/validation-master-v54.json": "6bc5059994acd3edb370a89c2219e0d01ba13481",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V54-B01-VALIDATION-FREEZE-001.json": "90fd5916bd503389d96bf6c0c89be8c6c168f8f1",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V54-B02-VALIDATION-FREEZE-001.json": "43e8df53f3b125f5928f9ef2753c015692f7360e",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V54-B03-VALIDATION-FREEZE-001.json": "b59722d985425a389be830457069d10ff3f33801",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V54-B04-VALIDATION-FREEZE-001.json": "971cd24c85d5bf6855e715ec22b20dc9b7c037dc",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V54-B05-VALIDATION-FREEZE-001.json": "c3c808eb7c81ea73b0d98b3ba95efb6076f5a472",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V54-B06-VALIDATION-FREEZE-001.json": "06ab224ac8ad1be322212ad95ea7396baf1b41f1",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V54-B07-VALIDATION-FREEZE-001.json": "87a97b6bb5605705a9a23ccd231ae9c4c40bd33d",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V54-B08-VALIDATION-FREEZE-001.json": "0689eeee45b449e7fd571853bf8b5bdc39011963",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V54-B09-VALIDATION-FREEZE-001.json": "9f1c55e8be75608cd1a0d716cecc9129a05c3b0a",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V54-B10-VALIDATION-FREEZE-001.json": "54b2d3667501e2e35d96fdf07d63c1f1a7ce7363",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V54-B11-VALIDATION-FREEZE-001.json": "2b75d2385069f933812b8f9986f870ac2837e09d",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V54-B12-VALIDATION-FREEZE-001.json": "dec194e54078e1e87d3d60f68c56a378429f954a",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V54-B13-VALIDATION-FREEZE-001.json": "c6dea813de344d6495393f50d5444f78f51fac8d",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V54-B14-VALIDATION-FREEZE-001.json": "3769a0713c0d71a7cd577b18365d697b78cac3ce",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V54-B15-VALIDATION-FREEZE-001.json": "9978734ada1ccb6f7b4900668192239d9ff96783",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V54-B16-VALIDATION-FREEZE-001.json": "c931186f954e1cee4eaa8923e29f0253636e15ee",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V54-B17-VALIDATION-FREEZE-001.json": "0f27923696cc25102eba83beeee1c3bade9bab64",
    "reports/assistant-results/history/PHASE03-SMOLTALK-V54-B18-VALIDATION-FREEZE-001.json": "e8c81c394116671988c3089ae77580a1c6c5675c"
}

def verify_validation_evidence():
    pre.require(len(PINS)==37,"VALIDATION_EVIDENCE_COUNT")
    for path,expected in PINS.items():
        pre.require(pre.blob_sha(pre.regular_bytes(path))==expected,"VALIDATION_EVIDENCE_PIN")
    return {"VALIDATION_METADATA_PINS":19,"VALIDATION_HISTORICAL_RECEIPTS":18}

def verify_start():
    raw=pre.regular_bytes("automation/dev-flow/requests/V85-start.json")
    request=json.loads(raw)
    receipt=json.loads(pre.regular_bytes("automation/dev-flow/receipts/V85-start.json"))
    pre.require(request=={"schema_version":1,"command":"START-DEV-FLOW","step":"V85"},"START_REQUEST")
    pre.require(all(receipt.get(k)==v for k,v in request.items()),"START_RECEIPT_IDENTITY")
    pre.require(receipt.get("status")=="PUBLISHED" and receipt.get("request_sha256")==pre.sha256(raw),"START_RECEIPT_INTEGRITY")
    pre.require(re.fullmatch(r"https://github\.com/Kusanagi8200/Mini-Kuzai/discussions/[0-9]+",receipt.get("github_url","")) is not None,"START_DISCUSSION_URL")
    pre.require(re.fullmatch(r"[0-9a-f]{40}",receipt.get("source_commit","")) is not None,"START_SOURCE_COMMIT")
    return receipt


AUTHORIZATION = "config/v85-execution-authorization-001.json"
RIGHTS_EVIDENCE = "config/v85-external-rights-review-001.json"
DESIGN = "config/v85-scientific-design-freeze-001.json"
REQUIRED_RUNTIME_PINS = {
    "tools/v85_scientific_runner.py",
    "tools/v85_scientific_mask_core.py",
    "tools/v85_scientific_controlled_loader.py",
    "tools/v85_scientific_external_loader.py",
    "tools/v85_synthetic_mask_reference.py",
    "config/v85-cpu-tensor-requirements.txt",
    "config/v85-hosted-locator-requirements.txt",
    ".github/workflows/v85-scientific-dual-preflight.yml",
    "tools/v85_execution_gate.py",
    "tools/v85_scientific_stage.py",
    ".github/workflows/v85-scientific-execution.yml",
    "tools/v85_hosted_locator_check.py",
    "tools/v85_hosted_normalization_check.py",
    "tools/v85_controlled_cpu_preflight.py",
    "tools/v85_cpu_adapter.py",
    "tests/test_v85_cpu_adapter.py",
    ".github/workflows/v85-cpu-adapter.yml",
    "config/v85-scientific-design-freeze-001.json",
}

def verify_execution_authorization():
    """Fail closed before external staging; START alone is not authorization."""
    verify_start()
    auth = json.loads(pre.regular_bytes(AUTHORIZATION))
    pre.require(auth.get("status") == "AUTHORIZED_HOSTED_SCIENTIFIC_ONLY", "EXECUTION_AUTHORIZATION")
    for key in ("external_rights_cleared", "privacy_review_cleared", "scientific_start_authorized", "runtime_implementation_frozen"):
        pre.require(auth.get(key) is True, "AUTHORIZATION_GATE")
    for key in ("training_authorized", "blind_authorized", "raw_data_release_authorized", "data_cache_authorized"):
        pre.require(auth.get(key) is False, "FORBIDDEN_SCOPE")
    pins = auth.get("git_blob_pins", {})
    pre.require(set(pins) == REQUIRED_RUNTIME_PINS | {RIGHTS_EVIDENCE}, "EXECUTION_PIN_SET")
    for path, expected in pins.items():
        pre.require(pre.blob_sha(pre.regular_bytes(path)) == expected, "EXECUTION_PIN")
    design_raw = pre.regular_bytes(DESIGN)
    pre.require(pre.blob_sha(design_raw) == "b494fcb9bb8d8a53ce8618344faed0ef555c2f77", "DESIGN_PIN")
    design = json.loads(design_raw)
    rights = json.loads(pre.regular_bytes(RIGHTS_EVIDENCE))
    pre.require(rights.get("status") == "REVIEWED_CLEARED_FOR_HOSTED_SCIENTIFIC_ONLY" and
                rights.get("selected_ids_sha256") == design["external"]["selected_ids_sha256"] and
                rights.get("data_revision") == design["external"]["data_revision"] and
                rights.get("selected_records") == 165 and
                rights.get("full_train_shard_staging_authorized") is True and
                rights.get("privacy_review_cleared") is True and
                rights.get("external_rights_cleared") is True and
                bool(rights.get("review_evidence")), "RIGHTS_EVIDENCE")
    return design

def verify_design_pins(design):
    for path, expected in design["git_blob_pins"].items():
        pre.require(pre.blob_sha(pre.regular_bytes(path)) == expected, "DESIGN_EVIDENCE_PIN")

if __name__=="__main__":
    try:
        for key,value in verify_validation_evidence().items():
            print(f"{key}={value}")
    except Exception as exc:
        print("VALIDATION_EVIDENCE=FAIL")
        print("ERROR_TYPE="+type(exc).__name__)
        raise SystemExit(1) from None
