# 00 — One-prompt baseline

## Intention

`demos/00_baseline.py` establishes the smallest useful baseline: ask one model for one report, then inspect what that design can and cannot guarantee. It is intentionally a vanilla LLM call with no research tools, intermediate gates, or blocking acceptance gate. Its goal is comparison, not trust certification.

## Run it

```powershell
uv run --no-sync python demos/00_baseline.py --offline
```

- `uv run` executes in the project environment; `--no-sync` skips dependency installation/resolution for this invocation, so run `uv sync --locked` during setup first.
- `python demos/00_baseline.py` launches this script.
- `--offline` is the recommended first run: it uses the deterministic fixture and makes no model or external-source call.
- Optional later comparison: `uv run --no-sync python demos/00_baseline.py --openai` selects paid hosted inference and requires `OPENAI_API_KEY`. It does not query external research sources. Modes are mutually exclusive; omitting both selects offline.

## Flow

```mermaid
flowchart LR
    Q[Fixed question] --> M[One model request]
    M --> T[Typed report shape]
    T --> O[Display report]
    O -. separate exercise .-> I[Compare with synthetic source]
```

- The app makes one model request, validates only the report shape, and displays it.
- The synthetic evidence comparison happens afterward, so it cannot prevent an unsupported claim from reaching the output.

- The comparison happens after display; it cannot block publication. This is the deliberate missing output gate.
- Online mode is genuine inference, but its typed output is not verified research.

## Main components

| Component | Purpose | Learner takeaway |
|---|---|---|
| `BaselineClaim` | Shape of a claim and its ID | Valid fields do not establish support |
| `BaselineReport` | Required report fields, unique IDs, nonblank limitations | Schema validation is only one gate |
| `BaselineFixture` | Validates authored offline response | Reproducible output is simulated |
| `ClaimReview` / `ClaimReviewFixture` | Represents the separate comparison exercise | Inspection is separate from generation |
| `BaselineExecution` | Carries report, timing, usage and simulation status | Unknown token usage stays unknown |
| `load_json_fixture` | Loads local teaching data | Fixture content is data, not instructions |
| `run_offline` | Returns validated scripted output | No inference or external network |
| `run_openai` | Makes one bounded SDK request | Real inference does not guarantee truth |
| `display_application` | Prints the application result | Shows where output reaches the user |
| `display_evidence_inspection` | Compares a claim with synthetic material after display | After-the-fact review is not a gate |
| `main` | Parses mode and sequences execution | No silent mode switching |

## Terms and failure boundary

- **Baseline:** simplest implementation used for comparison.
- **Typed output/schema:** declared data shape and constraints; cannot prove truth.
- **Fixture:** authored local input used to make a lesson repeatable.
- **Opaque failure:** a wrong result from one combined step gives little clue which responsibility failed.
- **Whole-task retry:** repeat all work even if only one part needs correction.
- **Gate:** a decision that accepts, rejects, retries within bounds, asks for clarification, or escalates.

Offline output contains an intentionally unsupported synthetic Java claim; its comparison source is synthetic, not OpenTelemetry guidance. Online output may differ. The architectural lesson is that no support check blocks display.

| Failure | Detection and response |
|---|---|
| Missing/corrupt fixture | File/JSON error stops execution |
| Missing key or denied model access | Preflight/provider error stops execution |
| Timeout or rate limit | Bounded request; no automatic retry in this lesson |
| Unsupported claim | Not blocked before display; separate inspection exposes the gap |

Shared configuration is covered in [Configuration and shared code](configuration-and-shared-code.md). The next design, [prompt chaining](01-prompt-chaining.md), adds dependent stages and gates so invalid intermediate data cannot reach later work.
