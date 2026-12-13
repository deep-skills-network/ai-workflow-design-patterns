# 06 — Bounded agent loop

## Intention

`demos/06_autonomous_agent.py` shows a model selecting its next authorized, read-only diagnostic based on observations. Offline mode is scripted for repeatability; online mode uses genuine model choices but only synthetic fixture tools.

## Run it

```powershell
uv run --no-sync python demos/06_autonomous_agent.py --offline
```

- `uv run` executes in the project environment; `--no-sync` skips dependency resolution/install for this command.
- `python demos/06_autonomous_agent.py` launches the agent lesson.
- `--offline` is the recommended first run. It uses scripted choices and a simulated cap example.
- Optional later comparison: add `--openai` for paid hosted inference; the model chooses among fixture tools, not external research sources. Omitting a mode defaults to offline.
- This repository has no Ollama or other local-model mode; offline execution uses scripted choices.

## Observe–decide–act flow

```mermaid
flowchart LR
    Q[Bounded question] --> M[Model proposes next action]
    M --> P{Python policy and argument gate}
    P -->|allowed| T[Read-only fixture tool]
    P -->|denied| H[Stop / partial handoff]
    T --> O[Validated observation]
    O --> M
    M --> F[Final answer or bounded stop]
```

- The model proposes a next action from observations, while Python validates arguments and authorizes only registered read-only tools.
- Each observation returns to the decision step until the model finishes or a code-owned bound produces a partial handoff.

## Components

| Component/function | Purpose | Why it matters |
|---|---|---|
| `ToolName` | Enum of permitted tools | Fixed capability set |
| `SearchQuery` / `validate_query` | Validate bounded arguments | Input gate is code-enforced |
| `ToolObservation` | Finding with fixture provenance and limitation | Output retains context |
| `AUTHORIZED_TOOLS` | Fixed tool registry | Prompt cannot add privilege |
| `execute_authorized_tool` | Counts and dispatches approved call | Central policy boundary |
| `search_docs_fixture` / `search_github_fixture` | Read-only synthetic handlers | No network or side effects |
| `run_scripted_loop` | Simulated adaptive loop | Reproducible, not model autonomy |
| `run_paid_agent` | SDK tools and Runner under bounds | Genuine model-directed choices |
| `display` / `main` | Reports tools, counters, stop reason | Makes partial outcome visible |

## Terms, controls, and failures

- **Agent loop:** observe, decide, act, observe until complete or stopped.
- **Tool calling:** model proposes a registered function; code validates and executes it.
- **Read-only:** inspect data without modifying systems.
- **Turn cap / tool-call cap:** separate maxima for model turns and tool executions.
- **Deadline:** total time limit, independent of call counts.
- **Partial result:** honest handoff of findings without claiming completion.
- **Authorization:** code decision that an action is allowed; model output never grants it.

Invalid arguments are denied; cap exhaustion returns partial results; real SDK turn exhaustion is caught if it occurs, but a paid run may finish earlier. The prompt is not the security boundary: the fixed registry, argument validator, read-only handlers, counters and deadline are. Real incident systems need identity/tenant controls, data minimization, audit, and human checkpoints.

This does not mean the full research application should be autonomous. Keep routing, plans, evidence, evaluation and stopping under workflow control; use an agent only where adaptive investigation helps. See [the full workflow](full-application.md) and [shared configuration](configuration-and-shared-code.md).
