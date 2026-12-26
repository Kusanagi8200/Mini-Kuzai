# Shared Inference Architecture

## Architecture decision

Decision date: 2026-12-25.

THE KUZ NETWORK adopts Extensa and Qwen4-35B-A3B-NVFP4
as its target shared local inference architecture.

The target architecture supersedes the historical
llama.cpp inference backend for application integration.

## Reference configuration

- Inference engine: Extensa.
- Model: Qwen4-35B-A3B-NVFP4.
- Architecture: Mixture of Experts.
- Speculative decoding: DFlash2 enabled.
- Reference KV cache mode: INT8.
- Target host: FHC2.
- GPU: NVIDIA GeForce RTX 5060 Laptop GPU.
- GPU memory: 8151 MiB.
- Maximum operationally validated context: 131072 tokens.
- Shared local inference endpoint: to be finalized.

## Experimental evidence

KUZ-TENSA qualification stages 07A through 07D
established the following results:

| Metric | Observed result |
| --- | --- |
| Median decode without DFlash2 | 58.68 tokens/s |
| Median decode with DFlash2 | 119.765 tokens/s |
| Paired DFlash2 gain | 102.7385% |
| Decode at 128K context | 91.19 tokens/s |
| Maximum observed VRAM | 7648 MiB |
| REST API at 16K | Operationally qualified |
| REST API at 128K | Operationally qualified |

These results support the architectural selection.

They do not establish universal performance superiority
or semantic superiority over every historical backend.

## Integration scope

- KUZ-TENSA: shared inference engine and qualification.
- KUZAI-CHAT: conversational inference.
- KUZAI-AGENTS: orchestration, streaming and tool calling.
- Mini-Kuzai: external assistant and scientific workflows.
- KUZAI-TRAIN: controlled inference-related interfaces.
- KUZAI-MONITOR: runtime metrics and observability.

Mini-Kuzai remains an independent from-scratch LLM
research project. Its scientific model is not replaced
by Qwen4.

Existing search, RAG, TTS, security and publication
workflows must retain their functional capabilities.

## Backend policy

Extensa is the selected target inference backend.

The historical llama.cpp service remains disabled.

Automatic fallback to llama.cpp or historical Qwen
models is prohibited.

Applications must report backend unavailability
explicitly instead of silently selecting another model.

Only one shared inference engine should own the GPU.

Historical benchmark reports must remain unchanged.

## Production acceptance gates

Production migration requires:

- REST API contract validation.
- SSE streaming validation.
- Native tool calling validation.
- Agent orchestration regression tests.
- Semantic and factual response qualification.
- Resource and concurrency validation.
- Service lifecycle and stability validation.
- Monitoring integration.
- End-to-end application acceptance.

The architecture decision authorizes integration
preparation, not an unconditional production deployment.

## Project safeguards

- No training execution.
- No Mini-Kuzai V87 execution.
- No BLIND dataset access.
- No unauthorized inference engine modification.
- No automatic llama.cpp restart.
- No context above 128K without explicit authorization.
- No deliberate NVMe KV spill without authorization.

## Current status

ARCHITECTURE_DECISION=ACCEPTED

INTEGRATION_PREPARATION_AUTHORIZED=1

AUTOMATIC_LLAMA_CPP_FALLBACK=0

SEMANTIC_SUPERIORITY_PROVEN=0

SSE_QUALIFIED=0

TOOL_CALLING_QUALIFIED=0

PRODUCTION_MIGRATION_COMPLETE=0

## References

https://github.com/Kusanagi8200/KUZ-TENSA

---

THE KUZ NETWORK

BUILD LOCAL. KEEP CONTROL. OWN THE STACK.

https://github.com/Kusanagi8200

<!-- KUZAI-EXTENSA-OPERATIONAL-START -->
## Operational inference architecture - 2026-12-25

The KUZ NETWORK uses Extensa v0.8.2 with Qwen4-35B-A3B
(NVFP4 MoE), DFlash2 speculative decoding and INT8 KV cache
as its primary local inference backend.

- Production context capacity: 16,384 tokens.
- Experimental context qualification: up to 131,072 tokens.
- Local OpenAI-compatible API: 127.0.0.1:8087.
- Dedicated systemd service: kuz-tensa.service.
- Hardware: Intel Core i9-13900H, 32 GB RAM,
  NVIDIA RTX 5060 Laptop GPU with 8 GB VRAM.
- Previous llama.cpp inference service: stopped and disabled.
- No automatic fallback.
- REST, SSE, tool calling and controlled shutdown qualified.

The 128K experimental context is not enabled in production.
Historical llama.cpp documentation remains historical evidence.

Extensa provides external inference assistance.
The scientific from-scratch LLM remains a separate research project.
No V87 execution, training or BLIND access has been initiated.
<!-- KUZAI-EXTENSA-OPERATIONAL-END -->

---

##### **`THE KUZ NETWORK - KUSANAGI8200 - @2026`**
