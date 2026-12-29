# MINI-KUZAI // PHASE 03 // V87 SCIENTIFIC PROTOCOL

#### **`STATUS: PROPOSED - NOT AUTHORIZED FOR EXECUTION`**

---

#### **`OBJECTIVE`**

Evaluate the scientific progression between the V62 cycle 02 checkpoint
and the final V81 checkpoint before deciding whether further training
is justified. Preserve all V86 scientific conclusions and restrictions.

---

#### **`V87-A - CONTROLLED GENERATION COMPARISON`**

- Baseline: V62 checkpoint-cycle-02.pt.
- Candidate: V81 checkpoint-last.pt.
- Six historical V63 VALIDATION prompts.
- Seeds: 6301, 6303, 6305, 6308.
- 24 generations per checkpoint, 48 primary generations.
- Temperature: 0.8.
- Top-k: 40.
- Top-p: 0.9.
- Maximum new tokens: 96.
- Identical decoding implementation and prompt order.
- Read-only inference using CUDA/BF16.
- Record checkpoint integrity before and after execution.
- Preserve all historical checkpoints without modification.
- A separate 48-generation replication requires explicit approval.

Automatic screening shall use the historical V63 language-screen rules.

Proposed candidate acceptance thresholds:

- Valid UTF-8: 24/24.
- Role leakage: 0.
- Zero-word generations: 0.
- Non-suspect generations: at least 18/24.

EOS completion, repetition, lexical coverage and paired differences
shall be recorded without treating lexical metrics as semantic proof.

A valid negative scientific result is not a technical execution failure.

---

#### **`V87-B - HUMAN BEHAVIORAL EVALUATION`**

Conditional on acceptance of V87-A.

Use the existing Phase 03 behavioral matrix with 18 families.
Verify actual VALIDATION coverage and freeze the evaluation items,
seeds and evaluation modes before execution.

Proposed scoring:

- 0: absent or contradictory.
- 1: partial.
- 2: correct.
- 3: strong and natural.

Required score: at least 2 for every applicable item.
No critical identity or behavioral failure is permitted.
Missing coverage shall be marked NOT_EVALUATED.
Multi-turn behavior shall not be inferred from single-turn tests.
Human evaluation shall remain distinct from automatic screening.

No full behavioral validation claim is permitted without complete
applicable coverage and completed human ratings.

---

#### **`V87-C - SCIENTIFIC TRAINING DECISION`**

Review the comparative evidence and behavioral results.
Determine whether additional training is justified and define
any subsequent training protocol under separate authorization.

No automatic training initiation is permitted.

---

#### **`EXECUTION AND SECURITY CONTROLS`**

- Public static and synthetic CPU checks on GitHub Actions.
- Private checkpoint inference on fhc2 after resource qualification.
- No service interruption without separate approval.
- No private prompts, outputs or checkpoint files published.
- GOGIT reports contain aggregate evidence only.
- No BLIND access.
- No START authorization implied by this proposal.
- No training authorization implied by a screening PASS.

---

#### **`CURRENT AUTHORIZATION STATE`**

- PROTOCOL_FROZEN=0
- SCIENTIFIC_EXECUTION_AUTHORIZED=0
- TRAINING_STARTED=0
- BLIND_ACCESS=0
- V87_STARTED=0

---

##### **`THE KUZ NETWORK - KUSANAGI8200 - @2026`**
