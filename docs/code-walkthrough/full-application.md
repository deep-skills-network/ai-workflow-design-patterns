# Full application walkthrough: Deep Research Assistant

## Intention

`deep_research/main.py` is the command-line boundary for a deterministic, offline end-to-end workflow. It selects a mode, configures a run ID, SQLite evidence/checkpoint store and local log, invokes workflow code, then renders status, claims, limitations and references. Modules beneath `deep_research/` separate decisions by responsibility.

> **Current implementation boundary:** the CLI accepts mode flags, but integrated workflow execution is offline-only. With `--openai` or `--live`, it validates paid configuration and explicitly stops; it does not run the full paid/live workflow. Demos 00, 01, 02, and 06 contain paid SDK execution paths. This distinction is important when reading the commands.

## Commands and flags

```powershell
uv run --no-sync python -m deep_research.main --offline
uv run --no-sync python -m deep_research.main --offline --scenario partial-failure
uv run --no-sync python -m deep_research.main --offline --question "Compare two observability platforms"
uv run --no-sync python -m deep_research.main --offline --run-id learner-01
uv run --no-sync python -m deep_research.main --offline --run-id learner-01 --resume
uv run --no-sync python -m deep_research.main --help
```

- `uv run`: use managed environment; `--no-sync`: skip install/resolution after `uv sync --locked`.
- `python -m deep_research.main`: `-m` imports and runs the module as a package entry point.
- `--offline`: deterministic fixture mode.
- `--scenario partial-failure`: injects one fixture worker failure; `default` is the normal fixture scenario.
- `--question`: replaces the default question; shell quotes keep the sentence one argument.
- `--run-id`: names the evidence/checkpoint scope for repeatable inspection.
- `--resume`: requests reuse of an existing checkpoint and requires the same request.
- `--db`: optional SQLite path override; `--log`: optional diagnostic log path override.
- `--help`: prints CLI options and exits.

## Architecture

```mermaid
flowchart TD
    CLI[main.py: parse, configure, render] --> R[router.py]
    R --> P[planner.py]
    P --> W[workers.py: scheduler]
    W --> E[evidence_store.py]
    E --> D[writer.py]
    D --> V[evaluator.py]
    V -->|revise| D
    V -->|research_again| P
    V -->|accepted / partial / escalate| CLI
    O[common runtime, limits, logs] -. governs .-> CLI
    O -. governs .-> W
```

- The CLI starts and renders the run; the workflow coordinates routing, planning, workers, evidence, writing, and evaluation.
- The evaluator sends presentation fixes to the writer and evidence gaps to targeted planning; shared runtime limits govern execution and stopping.

## Source file map

| File / main symbol | Purpose | Boundary to study |
|---|---|---|
| `main.py: run/main` | Parse options, configure logger/store, invoke workflow, print report | CLI and resource lifecycle |
| `router.py: offline_route/handle_route` | Choose quick/deep/clarify path | Classification does not grant authority |
| `planner.py: offline_plan/validate_plan` | Form targeted task graph and validate before dispatch | Reject malformed graph before work |
| `workers.py: run_plan/fixture_worker` | Schedule dependencies and preserve partial outcomes | Concurrency, timeout, cancellation |
| `evidence_store.py: EvidenceStore` | Persist evidence/checkpoints and resolve IDs | Run scoping, deduplication, parameterized SQL |
| `writer.py: offline_initial_draft/revise_draft` | Make flawed teaching draft, then revise | No invented citations |
| `evaluator.py: evaluate_offline` | Check fixture support and choose next path | Valid ID differs from supported claim |
| `workflow.py: DeepResearchWorkflow.run` | Own state machine, counters, loops, final state | Python controls decisions and stops |

## Two feedback paths

`revise` means enough evidence exists but presentation/citation needs correction. Send feedback to the writer and increment the writing-revision counter.

`research_again` means a material claim lacks supporting evidence. A writer cannot solve that by sounding more certain. Send the specific gap to the planner, run targeted tasks, ingest evidence, then rewrite and reevaluate. This increments a separate research-round counter.

- **ID validity:** does the evidence ID resolve in this run?
- **Support:** does the source substantively support the claim? This is a different check.
- Fixture support tags are author-written deterministic relationships, not a general semantic verifier.
- The integrated scenario repairs a nonexistent ID, then detects a valid-but-irrelevant source and requests targeted research.

## Gates, terms, and current limitations

The request is validated; plan graph is checked before dispatch; worker results are tied to task IDs/status; evidence IDs are generated in code; draft is evaluated before acceptance; workflow records partial/failure outcomes. SQLite run scoping is not production tenant isolation. The offline app uses authored fixtures, not live web/GitHub/paper research. Local logs are run-correlated diagnostics, not distributed traces. The shared runtime abstractions teach limits, but the integrated state machine remains an educational reference rather than durable production execution.

- **Checkpoint:** saved state for resuming a run.
- **Idempotent deduplication:** ingesting the same source again keeps its existing ID.
- **Parameterized query:** values are passed separately from SQL text to reduce injection risk.
- **Partial:** useful work exists, but one or more tasks/criteria remain incomplete.
- **Escalate:** stop automation and hand off.

| Failure | Outcome |
|---|---|
| Ambiguous/quick route | Clarification/limited response; no deep tasks |
| Invalid plan | Reject before dispatch |
| Worker failure | Preserve successes, block dependents, report partial when appropriate |
| Invalid evidence ID | Writer revision path |
| Existing but irrelevant evidence | Targeted research path |
| Missing checkpoint or request mismatch | Actionable CLI failure |
| Unexpected exception | Sanitized error code; preserve collected evidence |

See [Configuration and shared code](configuration-and-shared-code.md) for project files, defaults, flags, dependency management and shared contracts.
