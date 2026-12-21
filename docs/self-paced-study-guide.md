# Self-paced study guide

This is the course plan: it tells you what to do lesson by lesson. Start at the root [README](../README.md) and complete setup, skim the [theory quick reference](theory-quick-reference.md), then use this guide in order. Open the matching [code walkthrough](code-walkthrough/README.md) as you trace each implementation. The [docs learning hub](README.md) maps all supporting material; the organization guide is optional until you need to navigate or modify modules.

This guide turns the repository into a course you can complete without an instructor or the companion presentation. It tells you what to read, what to run, what to look for in the output, and what you should be able to explain before moving on.

The recurring question is deliberately realistic but not answered in advance:

> Should our enterprise adopt OpenTelemetry for observability across its Java microservices?

All offline evidence and outputs are synthetic teaching material. They demonstrate architecture; they are not an OpenTelemetry recommendation.

## How to study each lesson

Use the same five-step loop for every pattern:

1. **Predict:** read the lesson goal and predict which component should control execution.
2. **Run:** execute the offline command before reading all the implementation details.
3. **Trace:** follow one successful input and one failure through the code.
4. **Verify:** open the corresponding tests and find the containment assertion—what must *not* run after failure.
5. **Explain:** answer the checkpoint in your own words. If you cannot, rerun the demo with a small safe modification.

Checkpoints have no separate answer key. To check yourself, compare your answer with the matching [code walkthrough](code-walkthrough/README.md) and the [theory quick reference](theory-quick-reference.md), and confirm it against the behaviour the tests assert. Write your answers down (for example in a notes file on your experiment branch) so you can reuse them in the capstone. You are ready for the next lesson when you can answer the checkpoint and the lesson's tests still pass.

Stay in offline mode for the core course. It is deterministic, free, and makes architectural cause and effect easier to see. Paid inference adds nondeterminism and provider failure modes; it should be a later comparison, not the first learning path. For experiments, use a disposable branch or copy. Before undoing anything, inspect `git status` and `git diff`, then revert only the files you changed for the exercise; preserve unrelated work.

## Mental model: proposal versus control

Throughout the repository, keep two responsibilities separate:

| Model or scripted intelligence may propose | Python application code controls |
|---|---|
| A route | The allowlisted route-to-handler mapping |
| A task plan | Graph validation and worker authorization |
| Tool arguments | Parameter validation and whether the tool runs |
| A draft or revision | Evidence checks and acceptance |
| Another research step | Research-round, request, token, cost and deadline limits |

A typed model output is still untrusted input. Schema validity means “has the expected shape,” not “is true, authorized, relevant, or safe.”

## Setup checkpoint

From the repository root:

```bash
uv sync --locked
uv run --no-sync python --version
uv run --no-sync python -m pytest -q
```

Expected result: Python 3.12-compatible execution and all offline tests passing without network access. If setup fails, use the root README troubleshooting section before starting Lesson 1.

## Lesson 1 — Baseline: one prompt

Run:

```bash
uv run --no-sync python demos/00_baseline.py --offline
```

Read in this order:

1. `demos/00_baseline.py`
2. `fixtures/baseline_model_response.json`
3. `fixtures/sample_documents/baseline_java_source.txt`
4. `fixtures/baseline_claim_review.json`
5. `tests/test_baseline.py`

Look for the separation between application execution and the later educational evidence inspection. The baseline’s weakness is not that every one-prompt answer must be wrong. It is that consequential claims can reach output without an intermediate evidence gate.

Checkpoint: Why does discovering an unsupported claim after output not provide the same containment as validating it before publication?

Safe experiment: change only the unsupported fixture claim and its authored review, then rerun the demo and test. Do not change the source to make the claim appear supported.

## Lesson 2 — Prompt chaining

Run:

```bash
uv run --no-sync python demos/01_prompt_chaining.py --offline
```

Trace the three scenarios in `run_scenarios`: valid, missing field, and policy rejection. Then read `tests/test_prompt_chaining.py` and find the assertions that analyzer and writer invocation counts remain zero.

Checkpoint: Why is a policy rejection not retried, while a transient model transport error might be?

Safe experiment: add an unexpected field to the evidence payload. Predict whether `extra="forbid"` lets it reach analysis.

## Lesson 3 — Routing

Run:

```bash
uv run --no-sync python demos/02_routing.py --offline
```

Read `deep_research/router.py`, `common/schemas.py`, and `tests/test_routing.py`. Compare a valid `clarify` decision with malformed router output that safely becomes clarification. The route enum selects among existing application capabilities; it never grants new authority.

Checkpoint: If the router selects a valid handler and that handler times out, is that a routing failure or a handler failure? Why does the distinction matter operationally?

## Lesson 4 — Parallelization

Run:

```bash
uv run --no-sync python demos/03_parallelization.py --offline --time-scale 0.02
```

Compare sequential elapsed time with concurrent elapsed time. Then inspect the per-worker timeout path and confirm a timeout is not labeled success. Sectioning divides independent work; voting repeats a judgment and preserves disagreement.

Checkpoint: Why is parallel elapsed time near the longest independent task rather than the sum, and why might cost remain unchanged or increase?

Safe experiment: change the scale, not the conceptual durations. Do not assert P95 latency from this one run.

## Lesson 5 — Orchestrator-workers

Run:

```bash
uv run --no-sync python demos/04_orchestrator_workers.py --offline
```

Read `deep_research/planner.py` before `deep_research/workers.py`. The planner proposes an input-specific graph; Python validates uniqueness, dependencies, worker types and cycles before dispatch. The scheduler runs ready tasks and blocks dependents after prerequisite failure.

Checkpoint: Why must the entire plan be validated before the first worker starts?

Safe experiment: add a missing dependency in a temporary test and prove dispatch remains zero.

## Lesson 6 — Evaluator-optimizer

Run:

```bash
uv run --no-sync python demos/05_evaluator_optimizer.py --offline
```

Read `deep_research/evaluator.py` and `deep_research/writer.py`. Separate deterministic mandatory checks from fallible semantic assessment. Also separate technical retries from quality revisions: retrying a failed HTTP request is not the same as revising a valid but inadequate draft.

Checkpoint: Why must “research again” go to the planner rather than asking the writer to improve unsupported prose?

## Lesson 7 — Bounded agent loop

Run:

```bash
uv run --no-sync python demos/06_autonomous_agent.py --offline
```

The model may choose the next read-only diagnostic, but code defines the tool, validates parameters, counts calls and imposes an overall deadline and turn cap. No restart, rollback, shell, arbitrary URL or write capability exists.

Checkpoint: When would a fixed workflow be safer and easier to test than an adaptive agent loop?

## Lesson 8 — Complete Deep Research Assistant

Run:

```bash
uv run --no-sync python -m deep_research.main --offline --run-id self-study
uv run --no-sync python -m deep_research.main --offline --run-id self-study --resume
```

Trace the first run in this order:

1. `deep_research/main.py` — CLI/application boundary.
2. `deep_research/workflow.py` — code-owned transitions and loop limits.
3. `deep_research/planner.py` and `workers.py` — validated graph execution.
4. `deep_research/evidence_store.py` — stable run-scoped IDs and checkpoints.
5. `deep_research/writer.py` — evidence-constrained draft and revision.
6. `deep_research/evaluator.py` — invalid ID, missing support and acceptance checks.
7. `tests/test_workflow.py` — both feedback paths, caps and resume behavior.

The default fixture intentionally exercises two different feedback paths:

```mermaid
flowchart TD
    Evaluate[Evaluate draft] -->|Invalid citation ID| Revise[Writer fixes citation or wording]
    Revise --> Recheck[Evaluate revised draft]
    Evaluate -->|Evidence exists but is irrelevant| Plan[Planner receives specific evidence gap]
    Plan --> Research[Run targeted approved tasks]
    Research --> Ingest[Validate and store new evidence]
    Ingest --> Rewrite[Writer revises using stored evidence]
    Rewrite --> Recheck
```

- A citation-format or presentation problem returns directly to the writer; it does not start new research.
- An evidence gap goes to the planner, which proposes targeted tasks before the writer revises.
- Both paths return to evaluation, where the workflow can accept, continue within limits, or stop with a partial result.

Checkpoint: Which counters change in each path, and why must they remain separate under one overall deadline?

## Optional extension: External tools and trust boundaries

This is an optional reading extension after the eight core commands; no extra live run is required. Read `tools/web_research.py`, `tools/github_research.py`, `tools/papers_research.py`, and `tests/test_tools.py`. These are constrained adapters, not a general browsing framework. Notice HTTPS/host policy, validated repository identifiers, bounded query/results, disabled redirects and injected HTTP clients for testing.

Checkpoint: Why is a Crossref title and DOI useful for discovery but insufficient support for a claim about experimental results?

## Final capstone

Without reading the answer first, draw the workflow from question to accepted/partial result. Mark:

- every model or scripted-intelligence proposal;
- every Python-owned authorization or validation decision;
- every persistence point;
- every retry/revision/research counter;
- every place partial work can survive failure;
- every condition that prevents `accepted`.

Then compare your diagram with the [full application walkthrough](code-walkthrough/full-application.md) and the [code organization guide](code-organization.md), and run:

```bash
uv run --no-sync python -m pytest -q
```

Finally, make the one code change the capstone asks for: add one safe acceptance criterion, as described in the root README's [Capstone exercise](../README.md#capstone-exercise), and check it against the review checklist there.

You have completed the course when you meet the root README's [course completion criteria](../README.md#course-completion-criteria), your capstone change passes with the full test suite, and you can explain the architectural trade-offs without relying on exact fixture prose. Adding a route, a worker or a failure fixture as well is optional practice; the README's [After the core course: extending safely](../README.md#after-the-core-course-extending-safely) section says how.

## Where to go next

Use the [code-organization guide](code-organization.md) when changing module boundaries or extending the project. For a production system, identify the additional work required for authentication, tenant isolation, distributed durable execution, secret management, controlled egress, monitoring and human operational procedures; this teaching repository does not claim to supply those systems.
