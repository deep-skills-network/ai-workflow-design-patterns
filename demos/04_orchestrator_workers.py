"""Teach model-proposed decomposition with code-validated task graphs.

Two questions produce different plans. Python validates each complete graph before
dispatch, schedules ready tasks concurrently, waits for dependencies, and blocks
dependents after prerequisite failure. No repository writes occur.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.cli import add_mode_flags, selected_mode
from common.schemas import (
    ExecutionMode,
    ResearchPlan,
    ResearchRequest,
    ResearchTask,
    WorkerResult,
    WorkerStatus,
    WorkerType,
)
from deep_research.planner import InvalidPlan, offline_plan, validate_plan
from deep_research.workers import run_plan


@dataclass
class DispatchRecorder:
    """Make scheduling and zero-dispatch rejection observable in the lesson."""

    events: list[str] = field(default_factory=list)
    dispatched: int = 0
    active: int = 0
    peak_active: int = 0


def make_demo_worker(
    recorder: DispatchRecorder,
    failures: set[str] | None = None,
):
    async def worker(task: ResearchTask) -> WorkerResult:
        recorder.dispatched += 1
        recorder.active += 1
        recorder.peak_active = max(recorder.peak_active, recorder.active)
        recorder.events.append(f"start:{task.task_id}")
        try:
            await asyncio.sleep(0.01)
            if failures and task.task_id in failures:
                return WorkerResult(
                    task_id=task.task_id,
                    status=WorkerStatus.FAILED,
                    gaps=[task.objective],
                    error_code="synthetic_worker_failure",
                )
            return WorkerResult(task_id=task.task_id, status=WorkerStatus.SUCCESS)
        finally:
            recorder.events.append(f"end:{task.task_id}")
            recorder.active -= 1

    return worker


def worker_registry(worker) -> dict[str, object]:
    """Register only approved read-only worker categories."""

    return {
        WorkerType.WEB.value: worker,
        WorkerType.GITHUB.value: worker,
        WorkerType.PAPERS.value: worker,
    }


def synthesize_results(plan: ResearchPlan, results: list[WorkerResult]) -> str:
    """Synthesize only a complete, validated set of scheduler outcomes."""

    expected = [task.task_id for task in plan.tasks]
    actual = [result.task_id for result in results]
    if actual != expected:
        raise ValueError("scheduler results do not match validated plan order")
    counts = {status: 0 for status in WorkerStatus}
    for result in results:
        counts[result.status] += 1
    return ", ".join(
        f"{status.value}={counts[status]}" for status in WorkerStatus if counts[status]
    )


async def execute_valid_plan(question: str) -> tuple[ResearchPlan, list[WorkerResult], DispatchRecorder]:
    request = ResearchRequest(question=question)
    plan = offline_plan(request)
    validate_plan(plan)
    recorder = DispatchRecorder()
    worker = make_demo_worker(recorder)
    results = await run_plan(plan, worker_registry(worker), concurrency=3, timeout=1)
    return plan, results, recorder


async def demonstrate_blocked_dependency() -> tuple[list[WorkerResult], DispatchRecorder]:
    plan = ResearchPlan(
        tasks=[
            ResearchTask(
                task_id="BASE",
                worker_type=WorkerType.WEB,
                objective="Collect synthetic prerequisite evidence",
            ),
            ResearchTask(
                task_id="SYNTH",
                worker_type=WorkerType.WEB,
                objective="Synthesize only after prerequisite success",
                dependency_ids=["BASE"],
            ),
        ]
    )
    validate_plan(plan)
    recorder = DispatchRecorder()
    worker = make_demo_worker(recorder, failures={"BASE"})
    results = await run_plan(plan, worker_registry(worker), concurrency=2, timeout=1)
    return results, recorder


def invalid_plan_rejections() -> list[str]:
    """Return expected rejection messages; validation occurs before any worker exists."""

    messages: list[str] = []
    cycle = ResearchPlan(
        tasks=[
            ResearchTask(
                task_id="A",
                worker_type=WorkerType.WEB,
                objective="Collect synthetic evidence",
                dependency_ids=["B"],
            ),
            ResearchTask(
                task_id="B",
                worker_type=WorkerType.WEB,
                objective="Review synthetic evidence",
                dependency_ids=["A"],
            ),
        ]
    )
    try:
        validate_plan(cycle)
    except InvalidPlan as exc:
        messages.append(f"cycle rejected: {exc}; dispatched tasks=0")

    try:
        ResearchPlan.model_validate(
            {
                "tasks": [
                    {
                        "task_id": "X",
                        "worker_type": "shell",
                        "objective": "Run an unauthorized worker",
                        "dependency_ids": [],
                    }
                ]
            }
        )
    except ValidationError:
        messages.append("unknown worker type rejected by contract; dispatched tasks=0")
    return messages


def display_plan(
    question: str,
    plan: ResearchPlan,
    results: list[WorkerResult],
    recorder: DispatchRecorder,
) -> None:
    print(f"\nQuestion: {question}")
    print("Validated plan:")
    for task in plan.tasks:
        print(
            f"- {task.task_id}: worker={task.worker_type.value}, "
            f"depends_on={task.dependency_ids}, objective={task.objective}"
        )
    print(f"Scheduler events: {recorder.events}")
    print(f"Peak concurrent workers: {recorder.peak_active}")
    print(f"Validated synthesis: {synthesize_results(plan, results)}")


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    add_mode_flags(parser)
    mode = selected_mode(parser.parse_args())
    if mode != ExecutionMode.OFFLINE:
        raise RuntimeError(
            "this planner/scheduler lesson uses deterministic plans only; run it with --offline"
        )

    print("OFFLINE / SIMULATED")
    print("Pattern: Orchestrator-workers")
    print("Business problem: Java modernization with module plans, dependencies, integration tests, and rollback")
    print("Research analogy: questions produce different evidence task graphs")
    print("Control owner: planner proposes; Python validates, schedules, and stops")
    print("Safety boundary: read-only synthetic work; no repository writes or autonomous code changes")

    questions = (
        "Should we adopt Java instrumentation?",
        "Compare two observability platforms",
    )
    for question in questions:
        plan, results, recorder = await execute_valid_plan(question)
        display_plan(question, plan, results, recorder)

    blocked, blocked_recorder = await demonstrate_blocked_dependency()
    print("\nPrerequisite failure:")
    for result in blocked:
        print(f"- {result.task_id}: {result.status.value}; error={result.error_code}; gaps={result.gaps}")
    print(
        f"Dispatched tasks={blocked_recorder.dispatched}; dependent SYNTH was blocked, not dispatched"
    )

    print("\nInvalid proposals:")
    for message in invalid_plan_rejections():
        print(f"- {message}")

    print("\nBenefit: input-specific decomposition can adapt work to the question.")
    print("Limitation: dynamic plans require strict graph, scope, result, and integration validation.")
    print("Static parallelism uses a known task set; dynamic decomposition proposes an input-specific graph.")
    print("Takeaway: prefer a fixed plan when the work is stable, predictable, and easier to audit.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (RuntimeError, ValueError) as exc:
        raise SystemExit(f"error: {exc}") from None
