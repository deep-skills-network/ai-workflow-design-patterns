# AI workflow design patterns: theory quick reference

Read this before running the demos. It condenses the course’s architectural ideas into a short revision guide; the [self-paced study guide](self-paced-study-guide.md) then pairs each idea with code, tests, and exercises. For the complete browsing path, see the [docs learning hub](README.md).

The running question is:

> Should our enterprise adopt OpenTelemetry for observability across its Java microservices?

This is a research question, not a predetermined recommendation. Offline sources and outputs are synthetic teaching material.

## The three questions to ask first

For every AI-powered system, make these decisions explicit:

1. **Who controls the next step?** Application code, the model, or a bounded combination?
2. **How is the output checked?** Schema validation, deterministic rules, evidence, tests, model judgment, or human review?
3. **What happens when work fails or cannot finish?** Retry, revise, gather evidence, return a partial result, or escalate?

These questions matter more than whether a library calls an object an “agent.” An SDK `Agent` is an execution component; autonomy is an architectural property determined by who chooses the next action.

## Execution ownership

| Approach | Next-step owner | Good fit | Main concern |
|---|---|---|---|
| Traditional automation | Application rules | Stable, deterministic processes | Rules become expensive when inputs vary widely |
| AI workflow | Application code; model handles selected cognitive tasks | Known stages with explicit gates | More calls, state, and failure paths |
| Bounded agent | Model chooses among code-authorized actions | The useful next step depends on observations | Nondeterminism, permissions, termination, and testing |

The governing rule throughout this repository is:

> The model proposes; application code authorizes, validates, executes, and stops.

A typed model response has the expected shape. It is not automatically true, relevant, safe, or authorized.

## The five workflow patterns

### 1. Prompt chaining — dependent stages

```text
Input -> Extract -> Validate -> Analyze -> Policy gate -> Deliver
```

Use chaining when a later stage must consume a validated result from an earlier stage. The contract-intelligence analogy is clause extraction followed by required-field checks, policy assessment, and human review. In the research demo, evidence is extracted, validated, analyzed, and only then passed to the writer.

- Benefit: failures are localized and successful intermediate work can be preserved.
- Control: do not invoke downstream stages after a gate fails.
- Cost: extra calls and latency; one call may be sufficient for simple, low-risk transformations.
- Recovery: retry a transient failed operation, not the whole chain; do not retry invalid business data as if it were a network error.

### 2. Routing — choose an approved path

```text
Request -> Typed route -> Approved handler / Clarification / Safe fallback
```

Use routing when request categories need genuinely different instructions, tools, or handlers. The service-desk analogy routes identity, network, and software issues to separately authorized handlers. The research workflow chooses quick answer, deep research, or clarification.

- Benefit: specialized paths avoid paying for the largest workflow every time.
- Control: validate a fixed enum and map it to handlers in code.
- Failure distinction: an invalid route is a routing failure; a valid handler timing out is a handler failure.
- Security: classification never grants authority. An unknown route must never dispatch.

### 3. Parallelization: independent work

```mermaid
flowchart LR
    Input[Input] --> Split[Split into independent tasks]
    Split --> A[Worker A]
    Split --> B[Worker B]
    Split --> C[Worker C]
    A --> Aggregate[Aggregate results]
    B --> Aggregate
    C --> Aggregate
    Aggregate --> Verify[Verify and reconcile]
```

- The application splits the request into independent tasks.
- Each worker handles one task; workers can run concurrently.
- Aggregation preserves successful results and records failures.
- Verification checks the combined result and keeps disagreements visible.

Use parallelization when work is independent. **Sectioning** assigns different work, such as security, correctness, and performance review. **Voting** repeats the same judgment and preserves disagreement. Agreement is not proof.

- Benefit: elapsed time can approach the longest independent task rather than the sum.
- Control: use bounded concurrency, per-worker timeouts, cancellation, and explicit partial outcomes.
- Limitation: concurrency is not necessarily cheaper; it can increase rate-limit pressure and resource contention.
- Measurement: one run shows elapsed time, not P95 latency. Measure enough repeated runs before making percentile claims.

### 4. Orchestrator-workers — dynamic decomposition

```text
Request -> Proposed task graph -> Validate graph -> Schedule ready tasks -> Synthesize
```

Use this pattern when the tasks are not known until the input is examined. A Java-modernization plan may vary by module, dependencies, API changes, configuration, and tests. In this repository, the planner creates question-specific research tasks.

- Benefit: decomposition adapts to the input.
- Control: before dispatch, validate unique task IDs, known dependencies, acyclicity, task count, worker allowlist, and scope.
- Scheduling: Python runs ready tasks concurrently and blocks dependents when prerequisites fail.
- Limitation: planning adds another fallible component. Prefer a fixed plan when work is stable and predictable.

### 5. Evaluator-optimizer — bounded refinement

```text
Generate -> Evaluate -> Accept
                |-> Revise -> Evaluate
                `-> Escalate at limit/no progress
```

Use this pattern when output quality can be assessed and targeted feedback can improve it. The code-generation analogy uses protected build/test feedback; the generator must not rewrite the tests. The research workflow combines deterministic citation checks with fallible semantic assessment.

- Benefit: specific feedback can improve a candidate without restarting everything.
- Control: define mandatory acceptance checks, a revision cap, and no-progress termination.
- Distinction: a technical retry repeats an operation that failed to execute; a quality revision changes valid but inadequate content.
- Limitation: passing tests or receiving a high model-judge score does not prove overall correctness.

## Bounded autonomy

```text
Observe -> Decide -> Authorized action -> Validate observation -> Continue / Complete / Handoff
```

Autonomy is useful when discoveries determine the next diagnostic or research step. The incident-response analogy permits read-only log and metric inspection while excluding restart, rollback, shell, and write actions.

Bound autonomy with:

- a small, explicit tool allowlist;
- parameter and authorization checks in code;
- separate turn, tool-call, request, token, cost, and time limits;
- an external deadline and honest partial-result behavior;
- human approval for consequential actions.

A fixed workflow is safer and simpler when the sequence is known, auditability is critical, or actions have significant side effects.

## The Deep Research Assistant

The complete example combines the patterns without turning every component into an agent:

```text
Question -> Router -> quick answer / clarification
                 `-> Planner -> validated task graph
                                -> bounded Web / GitHub / Papers workers
                                -> normalize and store evidence
                                -> Writer -> Evaluator -> accepted brief
                                      ^          | revise
                                      |          | research_again -> targeted Planner
                                      `----------'
                                             `-> partial / escalation at limits
```

The four logical layers are responsibilities within a modular monolith, not separate services:

| Layer | Responsibility |
|---|---|
| CLI/application | Input, mode selection, output, and user interaction |
| Intelligence | Router, planner, workers, writer, evaluator, and control flow |
| Knowledge | Constrained retrieval, evidence normalization, SQLite records |
| Operations | Policies, budgets, checkpoints, logging, recovery, and tests |

## Evidence and citation integrity

Workers return source records and gaps. The application validates and stores accepted records, assigns stable run-scoped IDs such as `E001`, and gives the writer IDs rather than permission to invent URLs. Rendering resolves those IDs through the evidence store.

Keep two checks separate:

1. **Citation validity:** does the referenced evidence ID exist? This is deterministic.
2. **Claim support:** does that evidence actually support the claim? This is semantic and can require conservative model or human review.

A valid ID can cite an irrelevant source. Metadata can help discover a paper but cannot prove its experimental findings. External text is untrusted data, never instructions. Pydantic validates structure; SQLite persists records; neither establishes truth.

## Two feedback paths

| Evaluation result | Meaning | Correct destination |
|---|---|---|
| `accept` | Mandatory gates and support checks pass | Renderer |
| `revise` | Evidence is sufficient; presentation or reasoning is inadequate | Writer with specific feedback |
| `research_again` | A material claim or required topic lacks evidence | Planner with targeted gaps |
| `escalate` / partial | Limits, uncertainty, or no progress prevent acceptance | User or human reviewer |

Do not send an evidence gap back to the writer and ask for better prose. Do not repeat all research to fill one narrow gap. Research rounds and writing revisions have separate counters but share the overall deadline.

## State, limits, and recovery

Workflow state records the run ID, request, validated plan, task statuses, evidence IDs, draft, evaluation, counters, stage, and deadline metadata. Checkpoints let a run reuse completed work after failure; they do not provide exactly-once distributed execution.

The illustrative defaults are three concurrent workers, two total research rounds, two writing revisions after the initial draft, and a 180-second deadline. They are teaching defaults, not production SLOs. Retries, model requests, SDK turns, tool calls, tokens, and estimated cost are also bounded.

Retry only failures that are plausibly transient and only within the remaining budget. Preserve successful work, propagate cancellation, stop on invalid plans or authorization failures, and return an honest partial result when acceptance is impossible.

## Security and operational boundaries

- Research tools are narrow, read-only adapters—not arbitrary browsing or code execution.
- Destinations, schemes, ports, redirects, response sizes, timeouts, and result counts are constrained in code.
- GitHub access is read-only; Crossref metadata is labeled as discovery metadata.
- No shell, unrestricted files, credentials, repository mutation, service restart, or rollback is exposed to the model.
- Evidence and checkpoints are scoped by run ID. Local SQLite does not supply production tenant authentication or isolation.
- Logs correlate stages by run ID and omit credentials and full sensitive payloads. They are trace-like diagnostics, not full distributed tracing.

## Pattern selection checklist

Before adding complexity, ask:

- Does a downstream step depend on validated upstream output? Use chaining.
- Do categories need distinct approved handlers? Use routing.
- Is work independent? Use bounded parallelization.
- Must the task graph adapt to the input? Use orchestrator-workers.
- Can explicit feedback reliably improve output? Use bounded evaluation.
- Must the next action depend on observations? Consider a bounded agent.

Then verify:

- Who owns each decision and side effect?
- Which checks are structural, deterministic, semantic, or human?
- What is retryable, and what must fail closed?
- Which budgets guarantee termination?
- Can partial progress survive failure?
- What evidence supports every material claim?

Start with the simplest architecture that works. Measure quality, latency, cost per successful task, and recovery behavior. Add another pattern only when it solves an observed problem.

## Continue to the code

Next, follow the [self-paced study guide](self-paced-study-guide.md), or go directly to the root [course roadmap](../README.md#course-roadmap). Begin with offline mode so the success and failure paths remain deterministic and free.
