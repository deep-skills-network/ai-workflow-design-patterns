# 05 — Evaluator-optimizer with bounded refinement

## Intention

`demos/05_evaluator_optimizer.py` implements a deterministic generate/evaluate/revise loop around safe declarative data. It teaches protected checks and stopping rules without executing generated code or claiming simulated test outcomes are real.

## Run it

```powershell
uv run --no-sync python demos/05_evaluator_optimizer.py --offline
```

- `uv run` selects the managed environment; `--no-sync` skips package resolution/install during the lesson.
- `python demos/05_evaluator_optimizer.py` launches the example.
- `--offline` uses authored candidate/check data. No compiler or real test runner is invoked. The lesson has no `--openai` mode; omission also selects offline.

## Components and flow

| Component/function | Purpose | Boundary |
|---|---|---|
| `SafeChangeCandidate` | Bounded declarative candidate | No executable source |
| `ProtectedCheckReport` | Authored check results | Explicitly simulated |
| `generate_initial_candidate` | Creates known failing candidate | Repeatable start |
| `run_simulated_protected_checks` | Produces deterministic outcomes | Not a build system |
| `evaluate_candidate` | Applies mandatory rules and returns decision | Failure cannot be overruled |
| `apply_targeted_revision` | Applies recognized failure codes | Feedback grants no authority |
| `candidate_fingerprint` | Detects unchanged output | Helps stop no-progress loops |
| `make_flaky_evaluator` | Injects transient evaluator failure | Technical retry separate from revision |
| `refine` | Owns loop, counters and caps | Bounded accept/escalate |
| `no_progress_optimizer` | Exercises no-progress/cap path | Demonstrates handoff |
| `display` / `main` | Shows history and counters | Expected cap is not crash |

```mermaid
flowchart LR
    C[Candidate] --> T[Protected checks]
    T --> E{Evaluator}
    E -->|checks pass| A[Accept]
    E -->|actionable issue| F[Targeted feedback]
    F --> R[Revise within cap]
    R --> C
    E -->|failure / no progress / cap| H[Escalate]
```

- Protected checks evaluate each candidate before acceptance.
- Actionable feedback may trigger a bounded revision; failure, no progress, or reaching the cap leads to escalation.

## Terms and gates

- **Acceptance criteria:** mandatory properties required before accept.
- **Protected checks:** evaluator-owned checks the candidate cannot weaken.
- **Revision:** quality change using feedback.
- **Retry:** repeat after transient technical failure.
- **Escalation:** stop automation and hand off.
- **Fingerprint:** stable hash used to notice unchanged candidate.

Input schema bounds candidate values. Check report must match candidate version. Deterministic mandatory checks gate acceptance; a semantic assessment cannot override them. Technical retries and quality revisions have separate limits. Passing tests covers only tested properties, not all quality.

The full research workflow distinguishes `revise` (existing evidence can fix the draft) from `research_again` (planner must gather missing evidence); see [Full application walkthrough](full-application.md). Shared project flags/settings are in [Configuration and shared code](configuration-and-shared-code.md).

## Next design

This loop still has a fixed sequence. [Bounded agent](06-bounded-agent.md) is useful when observations determine which diagnostic to take next, while code retains tool permissions and termination.
