# Mini-Kuzai Phase 03 - V84 Frozen Matched-Flip-Set Protocol 002

Status --> **FROZEN FOR IMPLEMENTATION REVIEW / SCIENTIFIC EXECUTION NOT AUTHORIZED**

Date --> 2026-12-13

Supersedes for future implementation --> `phases/MINI-KUZAI-PHASE-03-V84-CROSS-COORDINATE-FLIP-SET-STABILITY-001.md` (preserved, unchanged, as proposal).

## Research question and identifiability

Does TRAIN-only refitting of the diagnostic coordinate on the frozen final V81
model preserve the *positions* whose teacher-forced top-1 predictions differ
between ORIGINAL and REVERSE_HISTORY_KEEP_LAST? The archived V82/V83
aggregate totals, 38 and 34, cannot determine their positional overlap.

This study measures coordinate-dependent numerical sensitivity only.
The outcome cannot demonstrate semantics, reasoning, contextual competence,
learning, statistical significance, causality or training readiness.

## Primary frozen inputs and provenance

- phase --> 03; V84 START GitHub Discussion #22, committed receipt `automation/dev-flow/receipts/V84-start.json`
- V84 START receipt git blob --> `697f9761a60be07f21999457be9e0b74455304e8`
- final model --> closed V81/V62 continuation, 136 optimizer steps, 1,181,302 exposure tokens; never change weights
- final checkpoint --> FHC2 `/root/Mini-Kuzai/runs/v62-margin-001/checkpoint-last.pt` (read-only; never copy to GitHub)
- cycle-2 and best checkpoints --> same FHC2 run directory; required for integrity checks and historical replay
- VALIDATION --> 36 immutable segments / 9,170 lexical target positions
- frozen paired prefixes --> ORIGINAL / REVERSE_HISTORY_KEEP_LAST; batch 32, 9,062 changed and 108 unchanged prefixes
- old coordinate --> inherited cycle-2 TRAIN mean, PC1 and frequency-residualized output profile, evaluated on final V81 checkpoint
- refitted coordinate --> final V81 checkpoint's TRAIN-derived mean, PC1 and frequency-residualized output profile, never fitted on VALIDATION
- V82 report blob --> `77da35e487d2e859a82a931948f8763c040b28af`
- V83 report blob --> `2094af213be902b537e244e83d63c999712a636b`
- V82 reviewed scorer blob --> `1e0d95235d23c0e7c3a56c3ee99257dc81c6f5f8`
- V83 reviewed refit scorer blob --> `0ee59a66f20aef72536495e47f4d1176ce5ec4a8`
- earlier V80 boundary method --> `tools/v80_decision_boundary_proximity_control.py`, reviewed Git blob `3f395ed8eeaab0caf957323ecd438dc83b5d14dc`
- V81 window --> CLOSED; training authorization --> 0; BLIND --> CLOSED; semantic validation --> 0

Hash pins are source blob identities, not a historical SHA-256 anchor for local checkpoints.
FHC2 must compute checkpoint SHA-256 **before and after** any subsequently
authorized read-only run; an unverified independent historical checkpoint
anchor must not be invented.

## Baseline replay and fail-closed conditions

Gate 0 checks the exact START receipt, V81 closure, V82/V83 immutable reports,
source Git blobs, clean synchronized main, safe runtime path, frozen TRAIN and
VALIDATION identities, zero active training lock and checkpoint SHA-256.
A read-only preflight must not load untrusted checkpoint pickle data from GitHub.

Gate 1 recreates the existing V82 and V83 aggregates **without changing
their source scripts or published evidence**, and requires all of:

- V82 final inherited top-1 prediction changes = 38 and sign changes = 38
- V82 final ORIGINAL/REVERSE correct = 2552/2560
- V82 positional coverage = 9170; input invariants = 9170
- V83 inherited replay = 38/38 and V83 refit = 34/34
- V83 refit ORIGINAL/REVERSE correct = 2576/2578
- V83 old/refit PC1 absolute cosine = 9645 basis points; residual cosine = 8658 basis points
- V83 TRAIN lexical = 294726; VALIDATION lexical = 9170; both arms batch = 32
- both evaluated paired-prefix sequences contain exactly 9062 changed / 108 unchanged prefixes
- no nonfinite score, wrong model shape or unauthorized dataset access

Any mismatch blocks Gate 2 before a new overlap statistic can be accepted.

## Event definition and positional alignment

Number the VALIDATION target positions in the **existing frozen scorer's
segment order and lexical-token filtering**, from 0 to 9169. Both coordinate
arms must use exactly these same positions and the identical checkpoint,
tokenizer, gold target, prefix pair, hidden-state scoring and execution path.

For coordinate c in {OLD, REFIT} and position i:

- `P_c(i) = [argmax(logits_original_c(i)) != argmax(logits_reverse_c(i))]`
- `S_c(i) = [torch.sign(alpha_original_c(i)) != torch.sign(alpha_reverse_c(i))]`

The top-1 logits are the unchanged V82 residual-profile construction
`alpha * residual_profile`; ties retain PyTorch `argmax` semantics.
`torch.sign(0) = 0`, distinct from either sign. Event labels are computed
on the same finite CPU-converted score pairs as the reviewed V80/V82 path.
Neither a sign event nor a top-1 event is assumed equivalent to the other.

For each event family independently, keep only **ephemeral per-batch**
boolean indicators of identical shape/order for OLD and REFIT. Aggregate
their four mutually exclusive cells:

- BOTH = OLD and REFIT
- OLD_ONLY = OLD and not REFIT
- REFIT_ONLY = REFIT and not OLD
- NEITHER = neither

For each family require BOTH + OLD_ONLY = 38,
BOTH + REFIT_ONLY = 34,
BOTH + OLD_ONLY + REFIT_ONLY + NEITHER = 9170,
and 0 <= BOTH <= 34. Mismatched or duplicated positions, absent
events, nonfinite values or mutable per-position records fail closed.

The published total 38/34 gives only a theoretical BOTH interval [0,34].
The actual overlap is unknown until independently authorized execution.

## Boundary sensitivity, prespecified

Use the **existing reviewed V80 definition** for each coordinate/position:

- `boundary_distance = min(abs(alpha_original), abs(alpha_reverse))`
- `crossing_distance = max(abs(alpha_original), abs(alpha_reverse))`
- sign class --> `torch.sign(alpha)`; strict top-1 event --> `argmax` inequality
- cumulative proximity bands --> 1e-5, 1e-4 and 1e-3 (inclusive `<=`)
- V80 also defines 1e-7 and 1e-6: preserve them for exact replay, but do
  not tune thresholds after observing V84 events.

For each prespecified band and each coordinate, count top-1 and sign events
within the band, and for each family report the number of common events
qualifying within BOTH coordinate arms' bands. This latter two-arm condition
is **not** equivalent to applying only OLD or only REFIT proximity. All
threshold counts must be monotone and no greater than their parent event counts.

No post-hoc filtering, new search over bands, or positioning by displayed
samples is permitted. Withheld individual outcomes cannot be used to change
the protocol.

## Reproducibility and aggregate-only evidence

A separately reviewed V84 implementation may extend **only the in-memory
scoring and event-counting path**; V80/V82/V83 code and archived reports must
remain byte-for-byte unchanged. It must provide independent counter
consistency checks, run the approved computation twice under the same
environment and assert identical integer aggregates and baseline replays.
A simple recomputation from a saved aggregate is not a second scientific run.

Do not retain or publish positions, token IDs, examples, prompts, outputs,
hidden states, per-position flags or raw score arrays. Temporary per-batch
arrays are released promptly and never written to disk. Report numeric
aggregate-only metrics through an explicitly reviewed GOGIT allowlist
(maximum 30 metrics per STEP_ID; split reports if needed). Required gates
include `SEMANTIC_VALIDATION_COMPLETE=0`, `TRAINING_AUTHORIZED=0`,
`TRAINING_STARTED=0`, `V84_BLIND_ACCESS=0`, `V84_PASS=1` only on full
pass, 9170-position coverage, two independently verified event partitions,
threshold monotonicity and checkpoint SHA-256 stability.

## Authorization and lifecycle

The existing START-DEV-FLOW V84 permits preparation, review, CPU-only
static checks and protocol freeze. This frozen document **does not** itself
authorize GPU execution or any new model inference. Scientific CPU/GPU work
on FHC2 needs a separately reviewed implementation, pinned source blobs,
passing preflight (including local checksum checks) and explicit approval
at that execution gate.

No training/optimizer/scheduler step, checkpoint mutation, new corpus,
BLIND inspection, generation, semantic claims, FINAL-DEV-FLOW V84 or
downstream media publication is authorized. GitHub-hosted CPU tests may
inspect only committed public source/reports and must never receive local
checkpoints, private TRAIN/VALIDATION contents or write credentials.

## Frozen-protocol exit checks

- V84 START and prior scientific closure evidence verified
- arithmetic bounds and sign/top-1 distinctions reviewed
- matched-position and threshold definitions fixed in advance
- regression tests pass on public CPU GitHub Actions
- frozen document and previous proposal are distinct versioned files
- no V84 scientific execution, BLIND, training or checkpoint mutation

---

##### **`THE KUZ NETWORK - KUSANAGI8200 - @2026`**
