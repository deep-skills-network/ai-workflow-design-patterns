# 03 — Parallelization: sectioning and voting

## Intention

`demos/03_parallelization.py` compares sequential and concurrent execution for a fixed set of independent work. It teaches sectioning (different specialists) and voting (multiple judgments), while exposing partial failure.

## Run it

```powershell
uv run --no-sync python demos/03_parallelization.py --offline
uv run --no-sync python demos/03_parallelization.py --offline --time-scale 0.01
```

- `uv run` runs in the project environment; `--no-sync` skips resolution/install for this invocation.
- `python demos/03_parallelization.py` launches the script.
- `--offline` uses simulated waits and fixture decisions. This lesson has no paid model mode; omission also selects offline.
- `--time-scale 0.01` scales the illustrative 2/4/6 second waits to 1% so the demo finishes quickly. The parser accepts 0.01 through 1; it changes simulated delay only, not worker logic.

## Flow and component map

```mermaid
flowchart TB
    P[Known task set] --> A[Security / Web]
    P --> B[Correctness / GitHub]
    P --> C[Performance / Papers]
    A --> G[Bounded gather]
    B --> G
    C --> G
    G --> R[Preserve success and failure]
    R --> V[Reconcile disagreement]
```

- The known task set is split among independent specialist workers.
- Bounded gathering preserves both successful results and worker failures; reconciliation checks disagreements before verification.

| Component/function | Purpose | Learner focus |
|---|---|---|
| Worker/result contracts | Describe task identity and status | Use a common output boundary |
| `WorkerSpec` / `WorkerResult` / `WorkerStatus` | Task definition and result contract | Preserve task identity and failure state |
| `ConcurrencyTracker` | Records simultaneous work for the lesson | Observe scheduling behavior |
| `parse_time_scale` | Validates the `--time-scale` input | Bound the simulation parameter |
| `simulated_io_worker` / `execute_worker` | Simulate work and apply timeout/semaphore | Worker and scheduler boundaries |
| `run_workers` | Runs a fixed worker collection | Limit concurrency and retain partial outcomes |
| `compare_timings` | Measures sequential and concurrent paths | Compare actual elapsed time to illustration |
| `partial_success_example` | Injects timeout while preserving completed tasks | Failure isolation |
| `reconcile_votes` | Compares repeated judgments | Preserve disagreement |
| `display` / `main` | Shows measured and illustrative timing | Do not confuse simulation with real workload |

The 2s/4s/6s durations are simulated: 12s sequential vs about 6s plus overhead ideally. Actual elapsed time is measured separately. One execution cannot estimate **P95**, the 95th percentile across many samples.

## Terms, gates, and failure behavior

- **Sectioning:** split work into distinct subtasks.
- **Voting:** ask multiple reviewers the same question and reconcile.
- **Concurrency:** overlap waiting tasks; not automatically cheaper or faster.
- **Semaphore:** async limit on simultaneous tasks.
- **Critical path:** longest dependency chain that determines minimum completion time.
- **Partial success:** retain completed work while reporting failed work.
- **Correlated blind spots:** reviewers share assumptions and may repeat one mistake.

| Boundary | Gate | Failure response |
|---|---|---|
| Worker input | Fixed, scoped objective | No unapproved scope expansion |
| Runtime | Semaphore and per-worker timeout | Timeout marks failure; sibling results survive |
| Worker output | Common type and task ID | Reject malformed/misattributed result |
| Aggregation | Reconcile duplicates and disagreement | Report honest coverage/gaps |

Cancellation propagates to the owner and is not success. Parallel calls can contend for provider/network capacity. [Orchestrator-workers](04-orchestrator-workers.md) addresses the case where the task set itself depends on the question.
