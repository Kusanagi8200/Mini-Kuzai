# Mini-Kuzai Phase 03 - V84 Cross-Coordinate Flip-Set Stability Protocol 001

Status --> **PROPOSED FOR REVIEW / START PUBLISHED / SCIENTIFIC EXECUTION NOT AUTHORIZED**

Date --> 2026-12-13

## Scientific question

V82 and V83 observed 38 and 34 context-order prediction changes, respectively, on the same final V81 checkpoint under inherited and TRAIN-refitted diagnostic coordinates. These are aggregate counts: they do not identify the individual positions in the two sets.

V84 asks whether the two sets of changed predictions overlap at matched positions, and how robust their overlap is to the numerical decision-boundary threshold. This is a stability study of a teacher-forced diagnostic, **not** a causal attribution, semantics, training result or conversation-quality claim.

The verified START-DEV-FLOW V84 receipt authorizes protocol preparation and public CPU-only preflight. It does not by itself authorize scientific CPU/GPU execution. This document is not a frozen execution protocol until separately reviewed.

## Frozen dependencies

- V81 closure --> `PHASE03-SMOLTALK-V81-FINAL-CLOSURE-001`
- final V81 model --> frozen V62 continuation, 136 optimizer steps, 1,181,302 exposure tokens
- V82 report --> `PHASE03-SMOLTALK-V82-POST-CONTINUATION-CONTEXT-ORDER-REPLICATION-001`
- V83 report --> `PHASE03-SMOLTALK-V83-POST-V81-REFITTED-COORDINATE-CONTEXT-ORDER-001`
- V83 results --> inherited prediction/sign changes 38/38; refitted prediction/sign changes 34/34
- common VALIDATION --> 36 frozen records, 9,170 lexical positions
- prefix pairs --> ORIGINAL versus REVERSE_HISTORY_KEEP_LAST, same-path batch 32
- perturbed/unchanged prefixes --> 9,062 / 108
- V84 START --> published GitHub Discussion #22 and committed `automation/dev-flow/receipts/V84-start.json`
- scientific training authorization --> 0; BLIND access --> 0; semantic validation complete --> 0

The V81/V82/V83 evidence, code fingerprints and historical GOGIT reports must remain unchanged.

## Proposed numerical experiment: matched flip sets

A. Reproduce V82 and V83 on the final V81 checkpoint, unchanged inputs and scoring path, with exact baseline aggregate gates **38/38** and **34/34**. If replay fails, stop before any new comparison.

B. For each of the same 9,170 indexed VALIDATION lexical positions, determine two ephemeral boolean indicators: whether the top-1 prediction differs between ORIGINAL and REVERSE_HISTORY_KEEP_LAST under the old coordinate, and whether it differs under the final TRAIN-refitted coordinate. Never persist individual positions, token IDs, prompts, hidden states or per-position flags.

C. Compute only public aggregate counts for the intersection, old-only, refit-only and neither sets. Require:
- old-only + intersection = 38
- refit-only + intersection = 34
- intersection + old-only + refit-only + neither = 9170
- 0 <= intersection <= 34
- counts of perturbed and untouched prefixes remain 9062 and 108
- identical token targets, prefix ordering, tokenizer, checkpoint and batch path in both arms

D. Compare sign-change overlaps separately under the same matched-position protocol. Do not assume a top-1 flip and a diagnostic sign flip select identical positions merely because aggregate totals match.

E. Report a bounded sensitivity analysis for prespecified absolute-margin bands of 1e-5, 1e-4 and 1e-3, with matched positions and no post-hoc threshold tuning. Specify the exact margin definition and tolerances in the reviewed implementation before execution.

F. Repeat the complete read-only computation deterministically. Only accept aggregates if all counters and input-invariant checks agree. If nondeterministic, stop and report a failed gate, not a scientific conclusion.

## Interpretation and limitations

Without intersection counts, the observed totals 38 and 34 alone allow overlap anywhere from 0 to 34. Any future overlap result describes coordinate-dependent numerical stability only. It does not demonstrate semantic context comprehension, model improvement, causation, statistical significance, or readiness for additional training.

The first permitted work is a **public CPU-only structural preflight on GitHub Actions**, checking the existence and consistency of this proposed protocol, archived public reports, START receipt and source safety boundaries. GitHub-hosted runners must never receive checkpoints, raw controlled corpus, private conversation data, or any token for a write-capable publication.

## Required fail-closed execution gates

Before any later FHC2 scientific run, separately review and freeze this protocol and implementation; verify source Git blob fingerprints; prove a clean synchronized main; verify V81/V82/V83 published evidence and V84 START; check that no training lock is active; verify all required local checkpoints' SHA-256 before and after; ensure no data cross-split leakage; require exact baseline replay; reject NaN/Inf, input mismatches, missing positions, nondeterministic aggregates or checkpoint changes.

After a reviewed scientific execution, publication may use **only** allowlisted nonnegative numeric GOGIT metrics (maximum 30 per report), each with an immutable unique STEP_ID. Public metrics must include training authorization 0, training started 0, BLIND access 0 and semantic validation complete 0. A CPU-only test pass is **not** scientific GOGIT success.

## Unchanged safety boundary

No optimizer step, training resumption, scheduler update, gradient update, checkpoint write, architecture/tokenizer/corpus change, BLIND read, example publication, raw text, token-level output, hidden-state persistence, YouTube/LinkedIn media FINAL, or FINAL-DEV-FLOW V84 is authorized. Any semantic decision, protocol freeze or scientific GPU execution remains a separate gate.

---

##### **`THE KUZ NETWORK - KUSANAGI8200 - @2026`**
