# AI Workflow Design Patterns

This repository is a complete self-paced course for experienced software engineers who want to design AI applications with explicit dependencies, routing, concurrency, planning, feedback loops, evidence, and operational controls. It can also accompany instructor-led **AI Workflow Design Patterns** sessions, but you do not need the presentation or a class to use it.

The course follows a progressive engineering story. It begins with a fluent but weakly supported single-prompt response and then introduces one workflow pattern at a time. Each pattern addresses a limitation discovered in the previous stage. The journey culminates in a bounded, evidence-backed Deep Research Assistant built around the illustrative business question: **Should our enterprise adopt OpenTelemetry for observability across its Java microservices?** The repository also connects each pattern to familiar enterprise scenarios such as contract intelligence, IT service management, pull-request review, Java modernization, code generation with test feedback, and incident investigation.

The teaching approach is architecture first, SDK second. Python owns authorization, dispatch, validation, budgets, retries, and stopping; the model contributes language understanding, structured proposals, and bounded tool choices. An SDK `Agent` is therefore presented as a useful execution component—not as an autonomous production architecture by itself. The examples deliberately include failure paths so that learners can see how a well-designed system rejects invalid output, preserves partial progress, and reports uncertainty honestly.

The repository is self-contained: the source code, synthetic teaching data, exercises, and tests provide everything needed to follow the course without the companion presentation.

> **Start here:** Set up the free offline environment below, then follow the sequence in the [docs learning hub](docs/README.md): skim the theory reference, then use the [self-paced study guide](docs/self-paced-study-guide.md) lesson by lesson with matching code walkthroughs.

> **Important:** Offline sources and outputs are synthetic teaching material. They are designed to demonstrate architecture and failure handling and must not be interpreted as an OpenTelemetry adoption recommendation or as real research findings.

The core course runs in `--offline` mode using authored fixtures and scripted decisions. Outputs labeled `OFFLINE / SIMULATED` are teaching examples, not generated research or real measurements. See the [fixture guide](fixtures/README.md) for details.

## Learning objectives

You will compare a baseline with prompt chaining, routing, parallel sectioning/voting, dynamic orchestrator-workers, evaluator-optimizer refinement, and a bounded agent loop. The final workflow adds typed contracts, evidence provenance, citation checks, SQLite checkpoints, partial outcomes, local correlated logs, and two separate feedback paths.

By the end of the course, you should be able to:

- Choose the simplest workflow pattern that fits a business problem.
- Explain whether Python or the model controls each execution decision.
- Design typed boundaries and validation gates between model calls.
- Safely route and dispatch only explicitly authorized work.
- Run independent I/O concurrently while preserving partial failures.
- Validate dynamic task graphs before executing them.
- Separate quality revisions from retries and additional research.
- Bound an agent by tool permissions, turns, requests, tokens, cost, and time.
- Build evidence-backed output with verifiable, run-scoped citations.
- Diagnose, resume, test, and evaluate an AI workflow honestly.

**Tool calling** lets a model propose a function call; application code still authorizes and executes it. The [theory quick reference](docs/theory-quick-reference.md) explains the other terms and core ideas used in the course.

## Recommended course pace

Plan for roughly **5 to 8 hours**, including setup, review, and the capstone. You can complete it in one sitting or spread it across four sessions. The [study guide](docs/self-paced-study-guide.md) is the lesson plan: for each lesson, run the offline command, trace a success and a failure, inspect the relevant code and tests, then answer its checkpoint. Use the matching [code walkthrough](docs/code-walkthrough/README.md) as you trace the implementation.

Stay offline for the core course. Consider paid inference only after you understand the code-controlled workflow and have chosen a budget.

### Suggested schedule

| Session | Lessons | Suggested time | Outcome |
|---|---|---:|---|
| 1 | Setup, baseline, prompt chaining, routing | 90 minutes | Recognize when one call is insufficient and introduce explicit control flow |
| 2 | Parallelization, orchestrator-workers | 90 minutes | Design concurrency and validate dynamic dependency graphs |
| 3 | Evaluator-optimizer, bounded agent | 90 minutes | Implement feedback and autonomy with explicit termination |
| 4 | Deep Research Assistant, recovery, security, evaluation and capstone | 2–3 hours | Trace the combined system and assess production gaps |

### Course completion criteria

You have completed the core course when you can run the seven demo commands, the full workflow command, and the test suite; explain both feedback loops; locate the runtime bounds; describe why a valid citation ID may still be irrelevant; resume a checkpointed run; and justify when you would choose a fixed workflow over an agent.

## Prerequisites and setup

- Python 3.12 (tested: 3.12.12)
- [uv](https://docs.astral.sh/uv/) (tested: 0.13.1)
- No API key for the default offline path

Install uv using the current [official installation guide](https://docs.astral.sh/uv/getting-started/installation/). Then, on Windows PowerShell or macOS/Linux:

```bash
uv sync --locked
uv run --no-sync python --version
uv run --no-sync python -m pytest -q
```

`uv sync --locked` prepares the environment from the committed lockfile. You are ready when Python reports the tested 3.12 series and the tests pass. If tests fail, resolve that before Lesson 1 so later failures remain meaningful. uv is the only dependency manager.

## Execution modes

The core course uses `--offline`, which is the default when no mode flag is supplied. The other modes are different in both cost and source access:

| Mode | Model inference | Research/source access | Availability |
|---|---|---|---|
| `--offline` | Scripted decisions; no model call | Authored local fixtures only | Available across the course; free and repeatable |
| `--openai` | Paid GPT-6 Luna through the official OpenAI Agents SDK and Responses API | Fixture data only; no live research requests | Implemented in demos 00, 01, 02, and 06. The integrated `deep_research.main` workflow is offline-only. |
| `--live` | Intended to use paid GPT-6 Luna | Intended to add permitted free public adapters, such as documentation, GitHub REST, and Crossref | Not implemented end to end. The integrated CLI validates paid configuration, then stops without running research. |

There is no Ollama or other local-model mode. `--offline` is a deterministic simulation, not local LLM inference.

For a demo that implements paid inference, copy `.env.example` to `.env`, set `MODEL_PROVIDER=openai` and `OPENAI_API_KEY`, and leave `OPENAI_MODEL=gpt-6-luna` unless you intentionally choose a documented override. `.env` never overrides explicit environment variables. Prompts and other model inputs are transmitted to OpenAI. Hosted SDK tracing is disabled; local logs are used instead.

### Free local inference with Ollama

The `--openai` flag means "real model inference". Set `MODEL_PROVIDER=ollama` (the `.env.example` default) to send it to a local [Ollama](https://ollama.com) server instead of OpenAI. No API key is needed and no prompt leaves your machine. This was tested with Ollama 0.31.2 and `llama3.1:8b`.

```bash
ollama pull llama3.1:8b
uv run --no-sync python demos/00_baseline.py --openai
```

| Variable | Default | Purpose |
|---|---|---|
| `OLLAMA_BASE_URL` | `http://localhost:11434/v1` | Ollama's OpenAI-compatible endpoint |
| `OLLAMA_MODEL` | `llama3.1:8b` | Any pulled model; demo 06 needs tool-calling support |
| `OLLAMA_OPERATION_TIMEOUT_SECONDS` | `120` | Per-request timeout (max 120); covers the first model load |

How the Ollama provider differs from OpenAI:

- It uses Chat Completions instead of the Responses API, at temperature 0, with no reasoning setting.
- Ollama cannot compile the schema keywords `minLength`, `maxLength` or `format`, or regex shorthands such as `\d`. Those length limits are left out of the schema sent to the model and restated as hints, and patterns are rewritten (for example, `\d` becomes `[0-9]`). Pydantic still validates every original constraint after the reply. If a small model breaks one, the demo reports a contract failure; this is the designed gate behaviour, not a setup error.
- The printed cost estimate still uses GPT-6 Luna list prices. Local inference is free.

Paid inference is optional. Missing credentials or model access produce an error; the application never silently switches modes or models. Use paid inference only with a bounded request/token budget. Pre-call limits reduce spending risk, but in-flight requests and provider billing mean the application cannot guarantee an exact dollar cap. Any reported cost is an estimate, not an invoice.

## Course roadmap

Run lessons 1 through 8 in order. Each command is free and deterministic in offline mode. For lesson explanations, use the [matching code walkthrough](docs/code-walkthrough/README.md); checkpoints and experiments are in the [study guide](docs/self-paced-study-guide.md).

| Lesson | Pattern and command | Main learning outcome |
|---:|---|---|
| 1 | Baseline: `uv run --no-sync python demos/00_baseline.py --offline` | See how a fluent single-call answer can make an unsupported claim; compare it with synthetic evidence after the response. |
| 2 | Prompt chaining: `uv run --no-sync python demos/01_prompt_chaining.py --offline` | Validate each stage before downstream work; observe schema and policy gates stop invalid input. |
| 3 | Routing: `uv run --no-sync python demos/02_routing.py --offline` | Map typed routes to approved handlers; malformed routes safely clarify. |
| 4 | Parallelization: `uv run --no-sync python demos/03_parallelization.py --offline` | Compare sequential and concurrent work; preserve two successes when one worker times out. |
| 5 | Orchestrator-workers: `uv run --no-sync python demos/04_orchestrator_workers.py --offline` | Validate question-specific task graphs before dispatch; invalid plans dispatch no tasks. |
| 6 | Evaluator-optimizer: `uv run --no-sync python demos/05_evaluator_optimizer.py --offline` | Apply targeted revision feedback and stop at a no-progress or revision cap. |
| 7 | Bounded agent: `uv run --no-sync python demos/06_autonomous_agent.py --offline` | Explore scripted read-only tool choices and honest behavior at a simulated cap. |
| 8 | Deep Research Assistant: `uv run --no-sync python -m deep_research.main --offline` | Trace invalid citation leads to writing revision; missing support leads to targeted research, then reevaluation. |

Every demo prints its business problem, control owner, stages, outcome, benefit, limitation, and takeaway. The parallel demo's `--time-scale` can shorten its simulated waits; expected 12s vs 6s is illustrative, while printed elapsed time is measured for that run. One run cannot establish P95 latency.

The baseline's evidence inspection is an educational comparison after its single response; it is not part of baseline execution and makes no second model call. In OpenAI mode, the response is nondeterministic, so the demo does not assume it contains the offline fixture's unsupported claim.

After Lesson 8, verify the suite:

```bash
uv run --no-sync python -m pytest -q
```

The [study guide](docs/self-paced-study-guide.md) contains the lesson checkpoints, safe experiments, recovery exercise, and capstone.

## Demo code walkthroughs

For an independent learning path through each demo—including file intention, component maps, terms, command flags, gates, configuration, and failure handling—see [docs/code-walkthrough/README.md](docs/code-walkthrough/README.md). The notes are architectural walkthroughs, not line-by-line code reviews.

## Choosing a pattern

| Pattern | Fit and controller | Benefit | Limitation / when not to use |
|---|---|---|---|
| Single prompt | Low-risk, simple transformation; model responds once | Minimal overhead | No stage evidence; avoid for consequential multi-source decisions |
| Chaining | Contract intelligence: extract clauses/locations, gate fields, assess policy, prepare review; Python sequences | Targeted retry | More calls/latency; one call is enough when no dependency gate matters |
| Routing | IT service desk: identity/network/software paths with separate authorized handlers; Python maps enum to handler | Specialized paths | Router and handler failures differ; skip for one safe path |
| Parallelization | PR security/correctness/performance reviews; Python schedules and aggregates | Shorter critical path | Not necessarily cheaper; rate limits, contention, cancellation, correlated blind spots |
| Orchestrator-workers | Java modernization plans modules/dependencies; model may propose, Python validates/schedules | Dynamic decomposition | Plan validation and integration are hard; prefer fixed plans for stable work |
| Evaluator-optimizer | Code candidate receives protected build/test feedback; Python enforces revisions | Actionable refinement | Passing tests/judge score is not proof; never run arbitrary generated code |
| Bounded agent | Read-only incident log/metric investigation; model chooses among authorized diagnostics | Adaptive next steps | Nondeterministic and harder to test; fixed workflows are safer for consequential operations |

**Sectioning** divides independent work; **voting** repeats judgments and preserves disagreement; **aggregation** combines results without erasing conflicts. The **critical path** is the longest dependent sequence. **Dynamic decomposition** creates an input-specific task graph. An **evaluator/optimizer** loop generates, checks, gives targeted feedback, and terminates at acceptance or a cap.

## Final architecture

```mermaid
flowchart TD
    Q[Question] --> R[Router]
    R -->|quick answer or clarify| X[Return limited response]
    R -->|deep research| P[Planner]
    P --> V{Validate task plan}
    V -->|valid| W[Bounded workers]
    V -->|invalid| H[Reject plan]
    W --> E[Evidence store]
    E --> D[Writer]
    D --> G[Evaluator]
    G -->|accept| A[Render cited brief]
    G -->|revise draft| D
    G -->|research missing evidence| P
    G -->|limit or uncertainty| H2[Partial result or handoff]
```

- The router sends quick questions and requests needing clarification to a limited response path; deep research continues to planning.
- Python validates the proposed task plan before dispatching bounded workers. Invalid plans are rejected without running workers.
- Workers return evidence to the store, and the writer uses that stored evidence to draft a brief.
- The evaluator accepts a supported draft, sends writing issues back to the writer, or sends evidence gaps to the planner for targeted research.
- If a limit is reached or uncertainty remains, the workflow returns a partial result or hands off instead of claiming acceptance.

The four logical layers—CLI, intelligence, knowledge, and operations—are modules, not microservices. **Retrieval** obtains permitted source data. This teaching app's **memory** is run-scoped SQLite evidence/checkpoints. A **checkpoint** is recoverable workflow state, not exactly-once distributed execution. A **trace/span** is correlated timing/context for a run/stage; these local logs are trace-like, not full OpenTelemetry tracing.

The evaluator first catches a nonexistent citation and asks the writer to revise without research. It then catches a material claim whose valid ID is irrelevant and asks the planner for only the missing evidence. Writing revisions and research rounds have independent counters under one deadline. Acceptance requires deterministic checks; fixture support tags are explicitly authored rather than inferred by substring matching. A model judge in paid/live mode remains fallible.

Run and recover:

```bash
uv run --no-sync python -m deep_research.main --offline --run-id class-demo
uv run --no-sync python -m deep_research.main --offline --run-id class-demo --resume
uv run --no-sync python -m deep_research.main --offline --scenario partial-failure
```

Expected default milestones include `Status: accepted`, `revise=1`, `research rounds=2`, and references `E001` through `E003`. Exact elapsed times may differ. In the partial-failure scenario, inspect the status and log rather than assuming every missing source must crash the run.

Outputs default to ignored `.local/`. The report is stdout; diagnostics go to `.local/logs/<run-id>.log`. The log includes run/stage/status/evidence/counters without keys or full source payloads. Resume verifies the same run ID and returns a completed checkpoint without repeating valid work; expired/incompatible production recovery needs stronger durable execution semantics.

## Safety and evidence boundaries

Retrieved text is untrusted data, never instructions. **Prompt injection** is content that tries to override system/tool policy; prompt wording alone is not a defense. Code allowlists tool names and destinations, validates parameters, uses HTTPS, disables automatic redirects, bounds response size/time/results, and offers no shell, filesystem traversal, credential, arbitrary URL, write, restart, or rollback tool.

GitHub access constructs read-only public REST URLs from validated identifiers. Crossref results are discovery metadata and remain `metadata_only`; titles do not prove findings. Documentation retrieval is an allowlisted fetcher, not a search engine. Residual DNS rebinding/egress risks require production network controls. Respect terms, robots policies, quotas, and `Retry-After`; never bypass paywalls. SQLite uses parameterized queries and run-scoped lookups, but does not provide tenant authentication/isolation.

Fixture URIs (`fixture://...`) and claims are synthetic. Do not mix them into a live brief. Conflicting sources must remain visible; unavailable evidence yields a gap or partial result. Human review remains important.

## After the core course: extending safely

To add a route, extend the `Route` enum, add an explicit code-owned handler mapping, and test malformed/unauthorized output. To add a worker, extend `WorkerType`, implement one narrow read-only adapter, validate its scope, register it explicitly, and test timeouts/cancellation. To add a fixture, label it synthetic and author explicit `supports` relationships. To add an acceptance criterion, implement a deterministic failure first, add a bounded remediation decision, and test cap exhaustion.

## Testing and evaluation

The default suite injects fixtures/temporary SQLite files and blocks accidental socket connections. It tests strict schemas, route fallback, duplicate/missing/cyclic graph rejection, stable deduplication, cross-run isolation, invalid IDs, support relevance, feedback caps, checkpoints, and unsafe URL rejection.

For an evaluation set, run the same authored questions through baseline and structured modes; record task success, supported-claim/citation validity, partial/recovery rate, elapsed latency, model requests, and provider-reported tokens/cost where available. Call results simulated unless real model/source runs were performed. Compute P95 only over enough repeated observations; overlapping stage times do not sum to wall time.

### Capstone exercise

Add one safe acceptance criterion to the offline workflow. Start with a failing test, implement the deterministic check, decide whether failure should cause `revise`, `research_again`, or `escalate`, and prove that the relevant cap terminates the loop. Your change is successful only if all previous tests still pass and no new network access is introduced.

Use this review checklist:

- Is model output treated as a proposal rather than authority?
- Are tool names, parameters, destinations, and side effects authorized in code?
- Are schema validity and factual support evaluated separately?
- Are deadlines, retries, concurrency, turns, calls, and feedback loops bounded?
- Are partial results and uncertainty reported honestly?
- Can an operator correlate and resume a failed run without exposing secrets?

## Troubleshooting

- **Setup:** If Python or tests fail after `uv sync --locked`, confirm you are using Python 3.12 and consult the [uv installation guide](https://docs.astral.sh/uv/getting-started/installation/).
- **Offline run:** Offline lessons need no API key. If a test fails, resolve it before proceeding; offline tests should not need network access.
- **Paid modes:** Set `OPENAI_API_KEY` in the ignored `.env` file. If access to `gpt-6-luna` is denied or unavailable, verify account access; the app does not select a fallback model. Never put keys in source or logs.
- **Run failures:** Invalid structured output is rejected; routing falls back to clarification and invalid plans dispatch no tasks. Only transient 429/5xx/timeouts may retry within bounded limits. Budget exhaustion returns partial or escalated status.
- **Lock mismatch (maintainers):** Run `uv lock`, review the lockfile diff, then `uv sync --locked`. Learners should not need to update the lockfile.
- **Experiment went wrong:** Run `git status` and `git diff` to see what you changed, then restore only those files (`git restore <file>`), or switch back to `main` and start a fresh experiment branch.
- **Still stuck:** Open an issue on this repository with your operating system, `uv --version`, the exact command and the full output.

## Technology choices and limitations

This is optional reference material; you can complete the core course without studying every dependency.

- **Python 3.12 and asyncio:** explicit orchestration and concurrent I/O still require careful cancellation and failure handling.
- **OpenAI Agents SDK:** provides `Agent`, `Runner`, typed outputs, and tools, but not business correctness, durability, or authorization.
- **Pydantic:** validates data shape, not truth.
- **HTTPX and Beautiful Soup:** support bounded HTTP and HTML extraction; network failures and site changes remain.
- **GitHub REST and Crossref:** provide public repository metadata and publication discovery; popularity or metadata alone is not fitness or experimental evidence.
- **SQLite:** provides local teaching persistence, not distributed multi-tenant storage.

Official model reference: [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna). The model supports Responses, function calling, and structured outputs, but access, charges, rate limits, and nondeterminism apply.

## License

This project is available under the [MIT License](LICENSE).

<!-- skillup-branding:start -->
## About the mentor

**Sanjay Negi** brings 22+ years of industry experience and helps experienced software engineers and technology leaders transition into high-value AI roles, including **AI Engineer**, **Forward Deployed Engineer** and **GenAI Architect**. He has trained more than 1,100 experienced engineers.

<p align="center">
  <img src="https://raw.githubusercontent.com/deep-skills-network/course-hub/main/assets/brand/skillupwithsanjay.png" alt="SkillUp with Sanjay logo" width="60">
</p>

<p align="center"><strong>#SkillUpWithSanjay</strong></p>

<p align="center">
  <a href="https://sanjaynegi.in/programs/" target="_blank" rel="noopener noreferrer"><strong>Join the program</strong></a>
  &nbsp;&middot;&nbsp;
  <a href="https://www.sanjaynegi.in" target="_blank" rel="noopener noreferrer">Website</a>
  &nbsp;&middot;&nbsp;
  <a href="https://www.linkedin.com/in/sanjay-negi-ai/" target="_blank" rel="noopener noreferrer">LinkedIn</a>
</p>
<!-- skillup-branding:end -->
