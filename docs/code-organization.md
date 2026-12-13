# Code organization and maintainability guide

This is a repository navigation and extension reference, not another step-by-step course. If you are learning the patterns, begin with the root [README](../README.md), then follow the [docs learning hub](README.md) and [self-paced study guide](self-paced-study-guide.md). Return here when you want to locate a responsibility, understand dependency direction, or decide where a code change belongs.

This repository teaches workflow architecture through its folder structure as well as through its runtime behavior. The goal is not to create the largest possible number of modules. It is to put each kind of decision in one predictable place, keep dependencies flowing in a clear direction, and make important behavior testable without paid inference or network access.

The project is a **modular monolith**: one Python application with logical boundaries. These folders are not independent services. Keeping them together makes the examples easier to run, debug, refactor, and test while still demonstrating separation of concerns.

## The organizing logic

Separate code by responsibility and rate of change:

- `demos/` answers: “How can I run and observe one pattern?”
- `deep_research/` answers: “How does the complete use case make decisions?”
- `tools/` answers: “How does the application communicate with an external source safely?”
- `common/` answers: “Which contracts and operational policies are shared?”
- `fixtures/` answers: “Which deterministic inputs let us learn and test offline?”
- `tests/` answers: “Which behavior and safety properties must remain true?”

This gives each concern one primary home. A router does not make HTTP requests, an HTTP adapter does not decide whether a research brief is acceptable, and a model-proposed route does not authorize a handler.

```mermaid
flowchart TD
    Learner[Learner] --> Demos[demos: individual pattern lessons]
    Learner --> App[deep_research main: complete application]
    Demos --> Common[common: shared contracts and runtime controls]
    App --> Workflow[deep_research: workflow and research decisions]
    Workflow --> Common
    Workflow --> Tools[tools: constrained public-source adapters]
    Workflow --> Fixtures[fixtures: synthetic offline inputs]
    Tests[tests] -. check .-> Demos
    Tests -. check .-> Workflow
    Tests -. check .-> Tools
```

- Start with `demos/` to study one pattern, or `deep_research/main.py` to follow the complete application.
- The demos and full application share contracts and operational controls from `common/`.
- The full workflow uses `tools/` for constrained external access and `fixtures/` for deterministic offline inputs.
- `tests/` checks the behavior of lessons, workflow decisions, and external adapters, including actions that must be blocked.

## Repository map

```text
ai-workflow-design-patterns/
|-- common/          shared contracts, model setup, budgets, logging and CLI helpers
|-- deep_research/   complete research use case and workflow orchestration
|-- demos/           independently runnable pattern lessons
|-- fixtures/        authored synthetic inputs and deterministic failure cases
|-- tests/           offline behavior, contract, security and recovery checks
|-- tools/           narrow read-only adapters at external trust boundaries
|-- docs/            learner-facing explanations and code walkthroughs
|-- README.md        course entry point and runnable command map
|-- pyproject.toml   package metadata and dependency declarations
`-- uv.lock          reproducible resolved dependency graph
```

- The tree shows where each kind of project material lives; each folder has one main responsibility.
- Runtime outputs and secrets are kept outside the source tree in ignored paths.

Generated databases, logs and reports belong under ignored `.local/`; they are runtime artifacts, not source code. Secrets belong in an ignored `.env`, never in fixtures or committed configuration.

## `common/`: stable shared building blocks

Use `common` for concepts required by more than one pattern or use-case module. It should stay small: “shared” is not a license to create a miscellaneous utilities drawer.

| File | Responsibility | Why it belongs here |
|---|---|---|
| `schemas.py` | Pydantic contracts, enums, run state, counters and limits | Every boundary uses the same field names and validation rules |
| `model_config.py` | Validated model selection and OpenAI Agents SDK construction | Provider configuration and tracing policy should be consistent |
| `model_backend.py` | Typed model-call helper | Keeps provider execution behind a narrow typed interface |
| `runtime.py` | Deadlines, request/retry budgets and cost estimates | Limits must apply across workflow stages, not inside one worker only |
| `logging_config.py` | Local structured context and redaction | Logs need consistent correlation and secret handling |
| `cli.py` | Mutually exclusive mode flags and shared teaching output | Shared CLI flags define offline, paid OpenAI, and currently unavailable live modes consistently |

Best practices demonstrated:

- Contracts use explicit types and reject unexpected fields at trust boundaries.
- Configuration is loaded once and validated before paid work begins.
- Runtime limits are data, making them visible, configurable within safe bounds, and testable.
- Provider imports can remain lazy so offline commands do not initialize paid execution.

Avoid putting research-specific routing, writing, or evidence decisions here. Those belong in `deep_research` even if another module calls them.

## `deep_research/`: use-case and workflow logic

This package contains the complete application behavior. Its modules correspond to decision-making stages, allowing each stage to be understood and tested separately while `workflow.py` owns their order and feedback loops.

```mermaid
flowchart LR
    Main["main.py<br/>parse and render"] --> Router["router.py<br/>classify safely"]
    Router --> Planner["planner.py<br/>propose + validate DAG"]
    Planner --> Workers["workers.py<br/>schedule bounded work"]
    Workers --> Store["evidence_store.py<br/>normalize + persist"]
    Store --> Writer["writer.py<br/>draft from evidence"]
    Writer --> Evaluator["evaluator.py<br/>deterministic checks"]

    Evaluator -- revise --> Writer
    Evaluator -- research_again --> Planner
    Evaluator -- accept / escalate --> Main

    Workflow["workflow.py<br/>budgets, transitions, checkpoints"] -. coordinates .-> Router
    Workflow -. coordinates .-> Planner
    Workflow -. coordinates .-> Workers
    Workflow -. coordinates .-> Store
    Workflow -. coordinates .-> Writer
    Workflow -. coordinates .-> Evaluator
```

- The CLI passes the request to the router, then the planner and worker scheduler gather evidence for the writer.
- The evaluator decides whether to accept, send a revision to the writer, or request targeted research from the planner.
- The workflow coordinates these stages and applies shared budgets, transitions, and checkpoints.

| File | Owns | Does not own |
|---|---|---|
| `main.py` | CLI inputs, application setup, readable final output | Research policy or evidence evaluation |
| `router.py` | Typed route proposal and safe parsing | Granting privileges to handlers |
| `planner.py` | Input-specific task graphs and graph validation | Running tasks or bypassing worker allowlists |
| `workers.py` | Dependency-aware bounded scheduling and partial results | Deciding whether the final brief is acceptable |
| `evidence_store.py` | Run-scoped SQLite records, stable IDs and checkpoints | Inventing or semantically interpreting evidence |
| `writer.py` | Drafts and revisions constrained to accepted evidence | Fetching missing evidence |
| `evaluator.py` | Citation, coverage and acceptance decisions | Silently repairing a failed draft |
| `workflow.py` | Stage transitions, counters, feedback loops and termination | Provider-specific HTTP details |

The central maintainability rule is that `workflow.py` coordinates components but should not absorb all their implementation details. A stage returns a typed result; the workflow decides what happens next. This keeps control flow explicit without creating a single untestable “god function.”

## `demos/`: executable architectural lessons

The numbered scripts form a progression rather than a reusable package API:

| Script | Adds one main idea |
|---|---|
| `00_baseline.py` | One fluent response can contain unsupported claims |
| `01_prompt_chaining.py` | Downstream calls run only after validation and policy gates |
| `02_routing.py` | A typed proposal maps to code-authorized handlers |
| `03_parallelization.py` | Independent work can run concurrently with partial failure |
| `04_orchestrator_workers.py` | Dynamic plans must be validated before scheduling |
| `05_evaluator_optimizer.py` | Quality refinement needs actionable feedback and a stop limit |
| `06_autonomous_agent.py` | Adaptive tool choice still needs permissions and bounded turns |

Each demo should be readable mostly as one file. That deliberate duplication favors teaching clarity over premature abstraction. Extract code into `common` or `deep_research` only when sharing it clarifies ownership rather than forcing learners to jump through many files.

A good demo includes a module docstring, business problem, control owner, stage names, success case, deterministic failure case, application response, benefit, limitation and takeaway. Comments should explain **why a boundary or control exists**, not translate every Python statement into English.

## `fixtures/`: deterministic teaching data

Fixtures are authored inputs, not trusted production evidence. They make offline runs free, repeatable and safe:

- `sample_documents/` contains short synthetic source excerpts.
- `sample_research.json` supplies structured offline research material.
- `failure_scenarios.json` names repeatable timeout, injection, invalid-plan and recovery cases.
- Baseline response/review fixtures deliberately separate generated output from its evidence audit.

Good fixtures are small, explicitly synthetic, free of secrets and private/copyrighted documents, and designed around one behavior. A fixture containing prompt-injection text remains **data**; application code must never execute it as an instruction. Do not hide business logic in large expected-output snapshots.

## `tools/`: narrow external adapters

Tools sit at a trust boundary. They translate validated application parameters into one constrained external operation and translate responses into bounded data or structured gaps.

| File | External boundary |
|---|---|
| `web_research.py` | Allowlisted HTTPS documentation retrieval and bounded text extraction |
| `github_research.py` | Read-only public GitHub REST metadata for validated repositories |
| `papers_research.py` | Crossref publication discovery, explicitly distinguished from claim evidence |

Keep authorization, URL policy, timeouts, response-size limits and sanitization in or immediately before the adapter. Do not accept arbitrary model-provided URLs, expose a generic shell, or let an adapter choose the workflow’s next stage. Dependency injection of an HTTP client lets tests use a mock transport without real network access.

## `tests/`: executable design claims

Tests are organized by architectural behavior rather than mirroring every source filename mechanically:

- `test_contracts.py` checks typed boundaries and input sanitation.
- `test_routing.py` proves malformed routes do not authorize dispatch.
- `test_planning.py` proves invalid graphs dispatch no workers.
- `test_evidence.py` checks stable IDs, deduplication and run isolation.
- `test_workflow.py` checks feedback loops, limits, partial results and resume.
- `test_tools.py` checks external-boundary policy.
- Demo tests check learner-visible output and failure containment.
- `conftest.py` blocks accidental network access for the default suite.

The most valuable assertions cover both the result and what **did not happen**. For example, a missing required field must produce a validation result *and* leave the writer invocation count at zero. This proves containment rather than merely checking an error message.

```mermaid
flowchart LR
    Input["Authored input"] --> Boundary["Validate contract"]
    Boundary -- invalid --> Reject["Typed rejection<br/>zero downstream calls"]
    Boundary -- valid --> Policy["Authorize in Python"]
    Policy -- denied --> Reject
    Policy -- allowed --> Execute["Bounded stage execution"]
    Execute -- transient failure --> Retry["Budgeted retry"]
    Execute -- permanent / exhausted --> Partial["Partial, failed or escalated"]
    Retry --> Execute
    Execute -- success --> Persist["Persist + continue"]

    Test["Offline test"] -. asserts outcome .-> Reject
    Test -. asserts containment .-> Execute
```

- Validate the input contract first; invalid data stops before execution.
- Python authorizes the operation before a bounded stage runs.
- A transient failure may retry within limits; a permanent failure or exhausted budget returns a partial, failed, or escalated outcome.
- On success, persist the result and continue. Tests check both the expected outcome and containment.

## Adding code without eroding the structure

When adding a feature, work from the boundary inward:

1. Define or extend the typed contract in `common/schemas.py` if it crosses modules.
2. Put use-case decisions in the smallest appropriate `deep_research` module.
3. Add an adapter under `tools` only for genuine external I/O.
4. Add small synthetic success and failure inputs under `fixtures`.
5. Add tests for the outcome, containment, limits and sanitized diagnostics.
6. Add or update a demo only when it improves the learning progression.
7. Let `workflow.py` coordinate the new result; do not let a model or adapter choose its own authority.
8. Update this guide if a folder’s responsibility or dependency direction changes.

Before introducing a new module, ask whether it establishes a meaningful boundary, owns a distinct policy, or enables isolated testing. If not, a small typed function in an existing module is usually easier to maintain.

## Reading path for learners

For a first pass, read `demos/00_baseline.py` and `demos/01_prompt_chaining.py`, then inspect `common/schemas.py`. Next trace one request through `deep_research/main.py` → `workflow.py` → planner/workers → evidence store → writer/evaluator. Finally, read the corresponding tests to see which architectural promises are executable.

The key lesson is not that every AI project needs these exact folders. The lesson is to make boundaries, authority, failure handling, state and external I/O visible in the code structure so future changes have an obvious and testable home.
