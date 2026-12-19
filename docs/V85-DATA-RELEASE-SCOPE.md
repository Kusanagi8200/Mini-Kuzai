# V85 — candidate data release scope

Status: ORIGINAL PROPOSAL / PARTIALLY APPROVED FOR ENGINEERING ONLY / V85 NOT STARTED

Operator confirmation received 2026-12-19 for controlled TRAIN, VALIDATION and the frozen tokenizer only. The operative read-only engineering scope is [V85 controlled CPU preflight protocol](V85-CONTROLLED-CPU-PREFLIGHT-PROTOCOL.md). The original candidate matrix and unresolved external/scientific gates below are retained for traceability. No transfer or access to the local pool is authorized.

## Verified engineering and operator evidence

- [Adapter synthetic hosted verification](../reports/assistant-results/history/V85-CPU-ADAPTER-SYNTHETIC-001.json).
- [Local inventory tool self-test](../reports/assistant-results/history/V85-DATA-RELEASE-INVENTORY-TOOL-001.json).
- [FHC2 operator aggregate](../reports/assistant-results/history/V85-DATA-RELEASE-INVENTORY-001.json): 39 local candidate entries; frozen tokenizer and external pool hash matches; private manifest integrity and mode 0600 reported PASS.
- Individual paths/digests, conversation bytes and the local manifest are not included in this report.

## Proposed eligibility matrix (not a release permit)

| Group | Frozen scope | Proposed handling | Outstanding gate |
| --- | --- | --- | --- |
| Controlled TRAIN | 19 files, 107 conversations | GitHub-hosted CPU preparation only after explicit release approval; prefer exact existing tracked blobs if verified | Confirm classification, rights and consent/privacy; no new public raw upload |
| VALIDATION | 18 files, 36 conversations | Separate immutable split; same narrow hosted preparation approval and isolated artifacts | Confirm classification, rights and consent/privacy; no VALIDATION use for fitting |
| V56 tokenizer | 1 file; digest matched locally | Exact frozen artifact only, read-only after approval | Confirm permission for hosted use and provenance |
| External DIRECT_KEEP | 165 frozen conversations: 86 persona, 68 general support, 11 legacy structured | Prefer reconstructing the exact approved subset from a pinned public source on GitHub runners; no export of the local full candidate pool | Establish exact upstream revision, source/subset redistribution terms, attribution and matching identities; fail on mismatch |
| Full external pool | One local 8000-record reservoir | Denied for transfer; integrity fingerprint only | Not a release candidate |
| Checkpoints, weights, derived hidden states, BLIND | Excluded | No access or transfer | Separate approval not provided |

The current [upstream dataset card](https://huggingface.co/datasets/HuggingFaceTB/smol-smoltalk) identifies Apache-2.0 (checked 2026-12-19), consistent with the historical V53 eligibility note. The immutable revision used in the original local pool and any particular upstream subset obligations have not been independently established. The card alone is not sufficient release evidence.

The trusted historical frozen TRAIN reference is 345 segments and 295416 unique exposure tokens across 272 conversations (107 controlled + 165 external). These are reference invariants, not V85 results. OASST1 remains outside this scope.

## Gates before real hosted preparation

1. Operator explicitly approves the proposed categories and confirms use rights and privacy classification for controlled TRAIN, VALIDATION and the frozen tokenizer. If classification is uncertain, keep that category local and blocked.
2. Establish precise public-source revision and subset rights/provenance; preserve required attribution and changes. If exact approved identities cannot be recreated from public inputs, stop; no silent substitution, no full pool export, no local CPU scientific fallback.
3. Create an immutable reviewed allowlist of approved inputs with source identities, digests, split, permitted handling, retention and output policy. No raw or reversibly encoded conversation data in publicly accessible artifact/cache/log output. Restrict access and delete temporary material; if confidentiality cannot be ensured on a public repository, use a separately authorized private execution location or stop.
4. Define and freeze objective, equivalence checks, exact source and runtime identity, data access permissions and no-training/BLIND boundaries; obtain separate START-DEV-FLOW authorization for scientific execution. Do not reuse historical training authorization.
5. Only after these gates, implement/test the approved-input builder and full ordered stream/mask parity on GitHub Actions. The synthetic adapter does not authorize or prove real-data equivalence.

DATA_RELEASE_AUTHORIZED=0

TRAINING_STARTED=0

BLIND_ACCESS=0

SCIENTIFIC_EXECUTION=0

NEXT_ACTION=OPERATOR_REVIEW_AND_SOURCE_PROVENANCE
