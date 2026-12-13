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

![01 prompt chaining workflow diagram with code symbols and color legend](assets/01-prompt-chaining.svg)

- `run_chain()` validates `ExtractionCandidate` into `ExtractedEvidence`, then applies source and untrusted-text policy before analysis.
- `validate_analysis()` and `validate_report()` are output/provenance gates; a failure stops later stages.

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
