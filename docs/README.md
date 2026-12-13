# Learning hub

This folder contains the explanations that accompany the runnable lessons. If you arrived here directly, start with the **Recommended self-paced path** below. The repository root [README](../README.md) is the course entry point and contains setup, execution modes, lesson commands, and the main reference material.

## Recommended self-paced path

1. **Orient and set up:** Read the root [README](../README.md), complete setup, and use `--offline` for the core course.
2. **Get the mental model:** Skim the [theory quick reference](theory-quick-reference.md) for pattern names and the distinction between model proposals and application-owned control. Return to it as needed.
3. **Study each lesson:** Follow the [self-paced study guide](self-paced-study-guide.md) in order. For every lesson, predict, run, trace, verify, and explain.
4. **Walk the code:** Open the matching lesson in [Code walkthroughs](code-walkthrough/README.md) as you reach it. The walkthroughs explain the implementation, gates, failure behavior, and how each example builds on the previous one.
5. **Trace the complete app:** Use the study guide's final workflow lesson and the [full application walkthrough](code-walkthrough/full-application.md).
6. **Review boundaries:** Use [Configuration and shared code](code-walkthrough/configuration-and-shared-code.md) for shared contracts and flags. Read [Code organization](code-organization.md) when you need the folder map, dependency direction, or guidance for extending the project.
7. **Finish and extend:** Complete the study guide capstone. The external-tools reading is an optional extension after the eight core commands; return to the theory reference for review.

```mermaid
flowchart TD
    Root[Root README and setup] --> Theory[Skim theory quick reference]
    Theory --> Study[Follow self-paced study guide]
    Study --> Lesson[Run each core lesson offline]
    Study --> Walkthrough[Open matching code walkthrough]
    Lesson --> Full[Trace the full application]
    Walkthrough --> Full
```

- The root README prepares the environment and points to this learning path.
- The theory reference introduces the concepts; the study guide sets the lesson order and exercises.
- Run each lesson offline and consult its walkthrough while tracing the code.
- Finish by tracing how the patterns combine in the full application.

## What each document is for

| Document | Use it when… |
|---|---|
| [Theory quick reference](theory-quick-reference.md) | You want the concepts, trade-offs, and pattern-selection mental model in a compact form. Read this before the lessons. |
| [Self-paced study guide](self-paced-study-guide.md) | You are taking the course alone and want the order, commands, checkpoints, experiments, and capstone. This is the learner's lesson plan. |
| [Code walkthroughs](code-walkthrough/README.md) | You want to understand what the demo and application files do, and where important gates and failures live. Read alongside the study guide, rather than as a second course plan. |
| [Code organization](code-organization.md) | You want to navigate or change the repository: module responsibilities, dependency direction, tests, and extension guidance. It is a reference, not a required lesson. |
| [Full application walkthrough](code-walkthrough/full-application.md) | You want to trace how the patterns combine in the Deep Research Assistant. |
| [Configuration and shared code](code-walkthrough/configuration-and-shared-code.md) | You need details on shared schemas, model setup, runtime limits, and CLI modes. |

The study guide tells you **what to do next**. The walkthrough explains **what the code is doing**. The organization guide explains **where code belongs** when navigating or extending the project. These documents complement each other; you do not need to read every reference before starting Lesson 1.

## Other repository material

- [Fixtures guide](../fixtures/README.md): explains the synthetic, offline teaching data.
- [Root README](../README.md): setup, commands, execution modes, safety boundaries, and course roadmap.
- [`AGENTS.md`](../AGENTS.md): contributor and implementation specification; it is not part of the learner path.

`implementation-plan.md` is a development progress tracker, not learner material. It is intentionally excluded from the public learner navigation.
