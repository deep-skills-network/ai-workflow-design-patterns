# 01 — Prompt chaining and gates

## Intention

`demos/01_prompt_chaining.py` shows a known sequence of dependent tasks. Python validates extraction before analysis and analysis before writing. The point is not merely to make several model calls: it is to put an application-owned acceptance boundary between them.

## Run it

```powershell
uv run --no-sync python demos/01_prompt_chaining.py --offline
```

- `uv run` executes in the managed environment; `--no-sync` skips resolution/install, so first run `uv sync --locked`.
- `python demos/01_prompt_chaining.py` launches the lesson.
- `--offline` is the recommended first run and uses deterministic scripted stage outputs.
- Optional later comparison: add `--openai` to select paid hosted inference for each stage. Inputs remain fixture documents, not live web research. Modes are exclusive; omission defaults to offline.

## Flow

```mermaid
flowchart LR
    D[Fixture document] --> E[Extract candidate]
    E --> S{Schema gate}
    S -->|valid| P{Source/content policy}
    S -->|invalid| X[Stop before analysis]
    P -->|allowed| A[Analyze]
    P -->|rejected| Y[Stop before writer]
    A --> V{Provenance gate}
    V -->|valid| W[Write report]
    V -->|invalid| Z[Stop]
```

- Each stage receives output only after the previous schema or policy gate passes.
- A failed gate stops the chain before the dependent analysis or writing stage.

Missing fields stop at the schema gate; counters show downstream calls were prevented. A synthetic instruction-like example exercises policy rejection. Successful intermediate output can be retained if a later stage fails.

## Main components

| Component | Purpose | Learner takeaway |
|---|---|---|
| `StrictStageModel` | Forbids extra fields and trims strings | Prevents contract drift |
| `ExtractionCandidate` | Allows missing fields to be represented | Application can reject instead of inventing |
| `ExtractedEvidence` | Accepted extraction contract | Only validated data proceeds |
| `EvidenceAnalysis` | Constrains finding and source | Provenance must survive stages |
| `ChainedReport` | Constrains final output | Writer preserves accepted source |
| `InvocationCounts` | Counts stage calls | Verify writer was not called after rejection |
| `validate_source_policy` | Checks fixture scheme, locator and text | Authorization belongs in code |
| `validate_untrusted_text` | Rejects lesson markers | Narrow demo rule, not general injection defense |
| `validate_analysis` / `validate_report` | Check source continuity | Gate each component output |
| `run_chain` | Owns order and early stops | Python controls execution |
| `offline_extract/analyze/write` | Deterministic stage substitutes | Repeatable and free |
| `make_openai_stages` | Creates typed SDK agents and bounded client | Genuine inference, separate calls |
| `run_scenarios` / `display` / `main` | Runs cases and presents outcomes | Expected rejection is not a crash |

## Terms, gates, and failures

- **Prompt chaining:** later work depends on accepted earlier output.
- **Input/output contract:** declared fields and limits at a component boundary.
- **Schema gate:** validates fields/types; it does not establish truth.
- **Policy gate:** checks whether content/source/action is allowed by application rules.
- **Provenance:** where a finding originated.
- **Untrusted content:** external text treated as data, not policy instructions.
- **Targeted retry:** repeat only a repairable/transient failed operation within bounds; policy rejection is not transient.

| Failure | Response |
|---|---|
| Missing field | Reject before analysis and writer |
| Disallowed source/content | Stop at policy gate; do not retry unchanged input |
| Timeout/rate limit/access error | Sanitized stage error; no automatic transport retry |
| Later stage changes source | Reject output |

The marker rule is intentionally not a general prompt-injection detector. Shared model and CLI configuration is in [Configuration and shared code](configuration-and-shared-code.md). More stages increase latency and cost. [Routing](02-routing.md) asks whether every request needs this chain.
