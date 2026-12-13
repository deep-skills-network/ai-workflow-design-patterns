# 02 — Routing to an approved handler

## Intention

`demos/02_routing.py` classifies a request into a small approved set of paths, then lets Python dispatch it. The aim is to avoid sending a definition through a full research process while retaining a safe clarification path.

## Run it

```powershell
uv run --no-sync python demos/02_routing.py --offline
```

- `uv run`: use the managed environment; `--no-sync`: skip dependency resolution after setup (`uv sync --locked`).
- `python demos/02_routing.py`: launch the routing lesson.
- `--offline`: deterministic routing without model/network. `--openai` selects paid inference. Modes are exclusive; omission defaults offline.

## Flow and components

| Component/function | Purpose | Learner focus |
|---|---|---|
| `quick_answer_handler` | Returns a limited definition | Not a cited adoption brief |
| `deep_research_handler` | Hands off validated question | Route does not itself perform research |
| `clarify_handler` | Requests missing scope | Clarification is a valid outcome |
| `HANDLERS` | Fixed enum-to-function mapping | Model cannot create paths |
| `dispatch` | Invokes only mapped handler | Python owns consequence |
| `evaluate_payload` | Validates proposal; distinguishes malformed from clarify | Fail safely on schema errors |
| `offline_router` / `make_openai_router` | Simulated or real classifier | Same contract, different inference source |
| `run_scenarios` / `display` / `main` | Exercises definition, adoption, ambiguity, malformed output | Rejections are expected results |

```mermaid
flowchart LR
    R[ResearchRequest] --> M[Router proposes enum]
    M --> V{RouteDecision valid?}
    V -->|No| C[Clarify safely]
    V -->|Yes| H[Python allowlist]
    H --> Q[Quick answer]
    H --> D[Deep research handoff]
    H --> C
```

- The router proposes one of the typed routes; Python validates it and looks up only an approved handler.
- Invalid routes clarify safely, and a valid route does not grant additional permissions.

## Terms and gates

- **Route:** category selecting an existing handler; not permission.
- **Allowlist:** fixed set of approved choices.
- **Fail closed:** invalid proposal cannot proceed to a potentially unsafe action.
- **Valid but wrong route:** structurally acceptable classification that misreads intent; measure with representative data.

The request contract bounds question/scope. An enum limits output to `quick_answer`, `deep_research`, or `clarify`. The handler mapping is the policy gate. A route must never imply identity or privilege. Router errors and handler execution failures are distinct. Do not invent confidence scores.

## Next design

For paid comparison run `uv run --no-sync python demos/02_routing.py --openai`; `--openai` means paid hosted inference using fixture data, not live research. Shared command flags are explained in [Configuration and shared code](configuration-and-shared-code.md). Routing selects a path but does not speed independent tasks within it. [Parallelization](03-parallelization.md) adds bounded concurrency and partial outcomes.
