"""Schedule validated research tasks with dependencies and bounded concurrency.

This module executes only approved worker callables supplied by the application.
It preserves successful siblings, blocks dependents after prerequisite failure,
turns ordinary worker errors into sanitized results, and propagates cancellation.
"""

from __future__ import annotations

import asyncio
import math
from collections.abc import Awaitable, Callable

from common.schemas import ResearchPlan, ResearchTask, SourceRecord, WorkerResult, WorkerStatus
from deep_research.planner import validate_plan

Worker = Callable[[ResearchTask], Awaitable[WorkerResult]]


async def run_plan(
    plan: ResearchPlan,
    workers: dict[str, Worker],
    concurrency: int = 3,
    timeout: float = 30,
    max_tasks: int = 8,
) -> list[WorkerResult]:
    """Run ready tasks concurrently and return results in original plan order."""

    validate_plan(plan, max_tasks=max_tasks)
    if not 1 <= concurrency <= 8:
        raise ValueError("concurrency must be between 1 and 8")
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout must be a finite positive number")
    required_workers = {task.worker_type.value for task in plan.tasks}
    missing_workers = required_workers - set(workers)
    if missing_workers:
        raise ValueError(f"no authorized implementation for workers: {sorted(missing_workers)}")
    semaphore = asyncio.Semaphore(concurrency)
    pending = {task.task_id: task for task in plan.tasks}
    results: dict[str, WorkerResult] = {}
    while pending:
        ready = [task for task in pending.values() if all(dep in results for dep in task.dependency_ids)]
        if not ready:
            break

        async def run_one(task: ResearchTask) -> WorkerResult:
            # Dependency completion is not enough: failed prerequisites must stop
            # downstream work rather than letting it operate on missing evidence.
            if any(results[dep].status != WorkerStatus.SUCCESS for dep in task.dependency_ids):
                return WorkerResult(task_id=task.task_id, status=WorkerStatus.BLOCKED, gaps=["prerequisite failed"])
            worker = workers[task.worker_type.value]
            try:
                async with semaphore:
                    result = await asyncio.wait_for(worker(task), timeout)
                if not isinstance(result, WorkerResult) or result.task_id != task.task_id:
                    return WorkerResult(
                        task_id=task.task_id,
                        status=WorkerStatus.FAILED,
                        error_code="invalid_worker_result",
                    )
                return result
            except TimeoutError:
                return WorkerResult(task_id=task.task_id, status=WorkerStatus.TIMEOUT, error_code="worker_timeout")
            except asyncio.CancelledError:
                # Cancellation is control flow from the owner, never normal success.
                raise
            except Exception:
                return WorkerResult(task_id=task.task_id, status=WorkerStatus.FAILED, error_code="sanitized_worker_failure")

        completed = await asyncio.gather(*(run_one(task) for task in ready))
        for result in completed:
            results[result.task_id] = result
            pending.pop(result.task_id)
    return [results[task.task_id] for task in plan.tasks if task.task_id in results]


def fixture_worker(sources_by_task: dict[str, list[SourceRecord]], failures: set[str] | None = None) -> Worker:
    """Build a deterministic no-network worker for demos and offline tests."""

    async def worker(task: ResearchTask) -> WorkerResult:
        await asyncio.sleep(0)
        if failures and task.task_id in failures:
            return WorkerResult(task_id=task.task_id, status=WorkerStatus.FAILED, error_code="fixture_unavailable", gaps=[task.objective])
        return WorkerResult(task_id=task.task_id, status=WorkerStatus.SUCCESS, sources=sources_by_task.get(task.task_id, []))
    return worker
