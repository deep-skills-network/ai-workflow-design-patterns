# 04 — Orchestrator-workers and plan validation

## Intention

`demos/04_orchestrator_workers.py` demonstrates input-dependent task decomposition: a planner proposes different task graphs for different questions, while Python validates and schedules them. The Java modernization analogy plans affected modules and dependencies; this demo performs no repository writes.

## Run it

```powershell
uv run --no-sync python demos/04_orchestrator_workers.py --offline
```

- `uv run`: use the prepared environment; `--no-sync`: skip dependency resolution after setup.
- `python demos/04_orchestrator_workers.py`: launch the lesson.
- `--offline`: deterministic plans and results. This lesson is offline-only; no `--openai` planner is implemented. Omission also selects offline.

## Components

| Component/function | Purpose | Gate/guarantee |
|---|---|---|
| `offline_plan` | Creates plans based on question/gap | Deterministic teaching planner |
| `ResearchPlan` / `ResearchTask` | Typed graph and task contract | Bounded fields and worker enum |
| `validate_plan` | Checks task count, IDs, dependencies, cycles, side effects | Runs before dispatch |
| `worker_registry` | Maps worker type to approved function | No arbitrary handler names |
| `run_plan` | Schedules ready work, handles dependencies | Bounds concurrency/time, preserves outcomes |
| `make_demo_worker` | Produces synthetic result/failure | No writes |
| `synthesize_results` | Matches results against plan order | Detects missing/mismatched output |
| `invalid_plan_rejections` | Shows cycle/unknown worker rejection | Zero dispatch on invalid plan |
| `main` | Runs valid plans and failure scenarios | Expected rejection is displayed |

```mermaid
flowchart LR
    Q[Question] --> P[Planner proposal]
    P --> V{Validate graph}
    V -->|invalid| X[Reject; dispatch zero]
    V -->|valid| S[Schedule ready tasks]
    S --> W[Approved workers]
    W --> R[Check results]
    R --> Y[Synthesize]
```

- The planner proposes a task graph, but Python validates it before any task is dispatched.
- Valid plans schedule approved ready tasks; invalid plans stop with zero dispatch, and only checked results reach synthesis.

## Terms and failure handling

- **Orchestrator:** coordinates and decomposes work.
- **Worker:** approved specialist callable for one task.
- **Dependency graph:** tasks are nodes; links mean prerequisite.
- **Cycle:** dependency loop with no valid order; **acyclic** means no loop.
- **Blocked:** task not run because a prerequisite failed.
- **Synthesis:** combine validated worker results.

A typed plan is not automatically safe. Validate unique IDs, known dependencies, no self-links/cycles, task cap, approved worker types, and objective scope before dispatch. Invalid plans are rejected before work. Worker failure is different: preserve successful siblings and block dependents. A fixed plan is simpler when work is stable.

## Next design

The command’s `--offline` flag selects deterministic execution; the shared uv flags are explained in [Configuration and shared code](configuration-and-shared-code.md). A valid plan can still produce an unsupported report. [Evaluator-optimizer](05-evaluator-optimizer.md) adds acceptance rules, feedback, and bounded revisions.
