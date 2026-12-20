# V86 controlled CPU workflow preflight 001

Date: 2026-12-20.

Engineering preflight only. V86 START and LinkedIn delivery are verified; V84 remains the latest validated scientific milestone. V85 technical closure is preserved.

The new workflow is strictly synthetic. It has no corpus loader, release gate, network data source, model/checkpoint or optimizer. Sparse checkout covers only twelve reviewed files: four historic Python sources, the CPU dependency lock, controlled allowlist metadata, committed V86 protocol and START receipt, and four new preflight files. The allowlist is verified as metadata and no listed data file is opened. No new data release or private transfer is authorized. The only installation is the existing SHA-256-locked CPU wheel set; no model, tokenizer artifact or corpus is downloaded. No caching.

Two fresh Ubuntu 24.04 GitHub-hosted replicas use Python 3.12 and pinned torch 2.6.0 CPU. Action code is commit-pinned. Each tests an invented fixed BPE recipe with independent whitespace grouping, merge implementation, serialization and greedy complete-pair packing against pinned V56 source and five extracted historical V62 functions. No tokenizer fitting. Tests include multilingual UTF-8, whitespace, exact context, multi-segment, multi-pair, batch sizes 1 and 8 with a remainder, split separation and eight negative guards. TRAIN-like synthetic masks are compared in memory elementwise, including padding, EOS, intermediate byte boundaries and exposure/predicted counts. VALIDATION-like synthetic fixtures test tokenization/segmentation only. The historical full-mixture build_boundary_index function is intentionally not invoked: it mandates external streams and full-mixture totals, which are outside V86 scope.

A third hosted job verifies replica identity, strict aggregate schema, SHA-256 sidecars and exact deterministic equality; uploads only aggregate numeric evidence and reviewed code/runtime identities. No tokens, masks, row IDs, texts or checkpoint data appear in artifacts. A failed gate blocks approval, not a local fallback.

The actual controlled execution workflow, exact loader scope, actual frozen tokenizer and real-data authorization are **not implemented or approved by this synthetic preflight**. A separate reviewed frozen execution workflow and explicit operator approval are required before any real corpus access. This preflight does not authorize or start training, BLIND, checkpoint access or scientific execution.

NEXT_ACTION=REVIEW_AND_FREEZE_V86_CONTROLLED_EXECUTION_WORKFLOW
