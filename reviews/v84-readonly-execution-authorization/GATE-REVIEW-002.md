# V84 runtime approval boundary — implementation review 002

Status: **TECHNICAL REVIEW ONLY — NOT APPROVED**  
Date: 2026-12-13  
Target: FHC2 (future read-only scientific execution only)

## Why this change is necessary

The existing GitHub Actions CPU safety check required a paired permit and independently reviewed approval. However, the V84 scientific controller itself initially validated only the committed permit. A manually invoked `--execute` could therefore reach the frozen model code without the second review receipt. Runtime approval checking must not be weaker than CI.

## Updated executable boundary

1. The controller still requires explicit `--execute` and fails immediately without the committed permit.
2. It requires a clean, synchronized `main` and byte-for-byte equality to the committed permit.
3. It validates the exact V84 protocol, controller source hash and permission scope.
4. **Before reading any checkpoint or importing Torch,** it now requires `v84_permit_transition_contract.inspect(ROOT) == "APPROVED_REVIEWED"`.
5. That independent contract verifies both a committed exact permit and a separately committed `APPROVAL-001.json`, their Git blob identities, and the approval's explicit `operator_authorization=true` field (spelled `explicit_operator_authorization` in the JSON contract). Training, BLIND and checkpoint-write authorizations must all remain false.
6. The independent operator decision remains mandatory: a preparatory PR, successful CI, GOGIT or this document **never authorizes scientific execution**.

No permit or approval file is introduced by this PR.

## Provenance

- Existing **historical** V84 readiness report: `PHASE03-SMOLTALK-V84-READONLY-READINESS-001`. Its audited scientific controller blob was `5a76022f66c14d33a04105511a177af30390081d`. Preserve the original report and its preflight producer unchanged.
- Updated scientific controller blob: `caffaad634076f2a9868fe388f745969e0099a1c`. Only its permission gate changed; the frozen V84 evaluation algorithm and the frozen V80/V82/V83 scientific sources are unchanged.
- The paired approval contract now pins the updated source blob.
- Existing SHA-256 preflight established three checkpoint hashes stable within that run, not a separately published historical SHA-256 anchor. Do not claim otherwise.

## Synthetic CPU tests

- Validate exact source/protocol pin continuity.
- Verify execution code calls the independent approval inspector **before** any scientific computation.
- Build a **temporary synthetic Git repository** containing the exact protocol/source files and test-only permit plus approval. Validate the two-file contract, then confirm tampered, missing or partial approvals fail closed.
- The temporary fixture is not an authorization for the actual repository. No model, checkpoint, dataset, BLIND or network publication is accessed.

## Next boundary

After all four public CPU jobs pass and this technical PR is merged: reconfirm the actual repository contains neither `automation/science/authorizations/V84-execute.json` nor `reviews/v84-readonly-execution-authorization/APPROVAL-001.json`. Verify FHC2 is synchronized before future preflight; the historical preflight is not automatically a new readiness certificate for the hardened controller.

**Remaining explicit decision:** operator approval for the narrowly scoped V84 read-only experiment; a separate committed permit and verified FHC2 integrity gate must follow. No training, BLIND, checkpoint mutation or FINAL publication is authorized.

---

THE KUZ NETWORK - KUSANAGI8200 - @2026
