# Code walkthroughs

These are implementation companions to the main course sequence, not a separate prerequisite. Start at the [root README](../../README.md), use the [docs learning hub](../README.md) to choose material, and follow the [self-paced study guide](../self-paced-study-guide.md) for lesson order and checkpoints. Open the matching walkthrough as you trace each demo.

These notes teach the design of the runnable examples, not every line of Python. Start with this page, then read demos 00–06 in order. The sequence begins with one vanilla LLM call and adds control only when a limitation motivates it. Each lesson begins with the file’s intention and includes commands, terms, components, gates, and failure behavior. Each SVG diagram uses color to distinguish AI calls, application control, contracts, source/tool work, and outcomes. The legend defines the colors; node labels point to the class, function, schema, or policy gate in the source files.

The recurring question is illustrative: **Should our enterprise adopt OpenTelemetry for observability across its Java microservices?** Fixture content is synthetic. Genuine paid model inference does not turn fixture evidence into genuine research or guarantee truth.

## Learning path

![Progression from a one-call baseline to a bounded agent](assets/pattern-progression.svg)

- Each step adds a control to address a specific limitation in the previous design.
- An agent is the last option in the sequence, not the default architecture; the application can still own the overall workflow.

| Demo | Pattern | Added control | Next question |
|---|---|---|---|
| [00 — Baseline](00-baseline.md) | One vanilla model call | Exposes a missing blocking evidence gate | How can bad intermediate output be stopped? |
| [01 — Prompt chaining](01-prompt-chaining.md) | Dependent stages | Schema and policy gates | Which workflow fits a request? |
| [02 — Routing](02-routing.md) | Select an approved path | Typed route and allowlisted dispatch | Can independent work run concurrently? |
| [03 — Parallelization](03-parallelization.md) | Sectioning and voting | Bounded concurrency and partial outcomes | What if tasks depend on the question? |
| [04 — Orchestrator-workers](04-orchestrator-workers.md) | Dynamic task graph | Validate plan before dispatch | Are completed results good enough? |
| [05 — Evaluator-optimizer](05-evaluator-optimizer.md) | Bounded refinement | Acceptance criteria and separate retry/revision limits | When should model choose next action? |
| [06 — Bounded agent](06-bounded-agent.md) | Observe, decide, act | Read-only tools and code-owned bounds | How does agent fit in workflow? |

Then continue to [Full application walkthrough](full-application.md) and [Configuration and shared code](configuration-and-shared-code.md). The latter explains project config, common contracts, flags, and commands. For broader preparation, see the [self-paced study guide](../self-paced-study-guide.md), [theory quick reference](../theory-quick-reference.md), and [code organization guide](../code-organization.md).

## How to reason about gates

A **gate** is an application-owned decision: accept, reject, retry within bounds, clarify, or escalate.

- **Input gate:** validate requests, parameters, plans, and source policy before work starts.
- **Output gate:** validate shape, identifiers, provenance, coverage, and support before downstream use.
- **Policy gate:** authorize tools/handlers/actions in ordinary code.
- **Runtime gate:** enforce deadlines, concurrency, call/retry/revision limits, and cancellation.
- **Human gate:** hand off consequential or unresolved decisions.

A typed schema cannot prove truth. A prompt cannot enforce authorization. Each component should define its accepted input, output contract, failure behavior, allowed actions, and runtime limit. When adding a component, ask: What can enter? What can leave? What validates it? Who can authorize it? What happens on failure? When must it stop?

## Command convention

Commands are written for PowerShell from the repository root; the same `uv run` commands work in macOS/Linux shells. First set up with `uv sync --locked`. `uv run` selects the managed environment; `--no-sync` avoids dependency installation/resolution on every demo run. `--offline` is deterministic and free; `--openai` explicitly selects paid hosted inference with fixture data; `--live` is not implemented end to end; no mode flag defaults to offline. Never treat a sample command as evidence it has been executed.
