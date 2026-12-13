# Mini-Kuzai Phase 03 - V84 scientific execution authorization review 001

Status --> **REVIEW PENDING / NOT APPROVED / NO SCIENTIFIC EXECUTION**

Date --> 2026-12-13

Companion state --> `reviews/v84-readonly-execution-authorization/REVIEW-001.json` (non-authorization). This document does not grant permission for model inference, dataset reads or other scientific execution.

## Reviewed facts (immutable public evidence)

- Last published GOGIT --> `PHASE03-SMOLTALK-V84-READONLY-READINESS-001`, main commit `0ac49c5d193aa291c90eaffb22edd53cd4085998`.
- Readiness audit report blob --> `48f481f1a19d4f453a8e20245af48d6616645dbc`.
- Readiness result --> `V84_PREFLIGHT_PASS=1`, `V84_PREFLIGHT_SOURCES_PIN=11`, `V84_PREFLIGHT_CHECKPOINTS=3`, `V84_PREFLIGHT_HASH_STABLE=1`.
- No historical independently recorded checkpoint SHA-256 --> `V84_PREFLIGHT_HISTORIC_SHA_PIN=0`. The preflight proved within-run stability, not independent historical file identity.
- Authorization --> `V84_PREFLIGHT_EXEC_PERMIT=0`; execution --> `V84_PREFLIGHT_SCIENTIFIC_EXECUTION=0`; training --> 0; BLIND --> 0.
- Frozen protocol V84-002 blob --> `52c6508be57bdc1f940cea04b8494681686705ea`.
- Current V84 execution source blob --> `5a76022f66c14d33a04105511a177af30390081d`.
- V83 source and V82 source remain pinned; V84 does not modify either. CPU tests are structural and synthetic; they are **not** a V84 scientific result.

## Scientific validity issue: the two event families are algebraically linked

The reviewed V82 scorer forms a rank-one diagnostic vector as `logits = alpha * residual_profile`. For strictly positive alpha, the top-1 label is the largest residual-profile coordinate; for strictly negative alpha, the top-1 label is the smallest. At alpha zero, all products tie and PyTorch argmax returns its tie-selected index. This follows directly from scalar multiplication of a fixed vector.

**Consequence:** V84 sign changes and V84 top-1 changes can be tightly coupled by construction. The V82/V83 empirical pairs of equal totals (38/38 and 34/34) do not constitute two independent confirmations of context sensitivity. The events may diverge only according to the profile's extrema, zero/tie behavior and finite-precision scoring. Their position-level partitions must still be verified separately, as fixed in V84-002. This design cannot measure free-generation performance or semantic context comprehension.

Before approval --> perform code-only review of residual-profile extrema and rank-one interpretation (do not access private dataset or execute the model to resolve it). Require an explicit statement in any subsequent report distinguishing *diagnostic* prediction events from model-native next-token logits.

## Technical review: hard gates

The existing source `tools/v84_matched_flip_set_control.py` is inert without `--execute` **and** a separately committed exact-match permit at `automation/science/authorizations/V84-execute.json`. None is present. The current frozen source requires clean, synchronized `main`, exact source and protocol blobs, V83 report/START receipt, no training lock, local checksum verification and full replay of V82 and V83 before new event counts. A second independent matched pass must reproduce the first.

The following transitions remain unresolved and **block approval**:

1. **Metric publication readiness:** The current `tools/gogit_public.py` allowlist contains V84 readiness fields but **not** the V84 scientific event counters. A reviewed GOGIT producer and numeric field mapping (maximum 30 metrics per immutable STEP_ID, no per-position data) must be implemented and CPU-tested in a separate PR *before* running the expensive scientific experiment. Do not confuse an execution terminal dump with a published GOGIT report.
2. **Permit-transition CI:** `tests/test_ci_public_safety_001.py` currently asserts that the future permit file is absent. An approved authorization PR would legitimately invalidate this check. A reviewed state-machine test must distinguish `REVIEW_PENDING` and future committed `APPROVED` while continuing to reject unapproved, symlinked, untracked or modified permits. **Do not simply delete or bypass the negative test.**
3. **Readiness-transition preflight:** `tools/public-audits/phase03_v84_cpu_readiness_001.py` also rejects the presence of any execution permit. Its already published non-authorization evidence remains immutable; the authorization stage requires a separate, new audit, not re-running or rewriting this historical one.
4. **Checkpoint provenance:** SHA-256 before/after on FHC2 was verified for three files. Do not invent a historical anchor. Before any actual run, independently check the runtime manifests, frozen lineage, and current checkpoint hashes, retaining those hashes locally and checking no mutation afterward.
5. **Runtime and privacy:** Verify no active training lock, strict TRAIN-fitted coordinate with VALIDATION-only scoring, frozen tokenizer and 9,170 paired lexical positions; no BLIND, prompt examples, token IDs, per-position flags, raw scores, hidden states, or checkpoint copies in any public report. Preserve SHA and source identities V80/V82/V83 byte-for-byte.
6. **Explicit operator authorization:** Only a subsequent explicit authorization of this specific V84 read-only scientific experiment, after all technical and scientific gates are passed, may lead to a *separate* committed permit with `command=AUTHORIZE-V84-READONLY-EXECUTION`, `status=APPROVED`, exact source and protocol blobs. Permission to prepare a review, merge a review PR, run GitHub CPU checks or invoke GOGIT is **not** this authorization.

## Proposed execution sequence after future approval

Review/fix open issues --> rerun public CPU tests --> verify submitted changes and GitHub PR --> separately receive explicit authorization --> validate authorization audit and committed permit --> verify clean, synchronized FHC2 main and checkpoint provenance --> launch a single reviewed read-only execution --> independently verify baseline, both matched passes, boundary monotonicity, local checkpoint SHA256 --> publish numeric-only GOGIT receipts after successful review.

Each step stops on first failure. No optimizer steps, scheduler updates, gradient calculations, checkpoint writes, BLIND reads, private-data publication, FINAL-DEV-FLOW V84 or YouTube/LinkedIn FINAL are allowed by this review.

## Current decision

**NOT APPROVED.** No execution permit created. No scientific run launched. The next authorized work is limited to solving the metric-publishing and permit-transition review gates in public CPU-only CI, with separate source review and no run on FHC2.

---

##### **`THE KUZ NETWORK - KUSANAGI8200 - @2026`**
