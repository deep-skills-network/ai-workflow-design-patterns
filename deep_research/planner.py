"""Create input-specific research tasks and validate the entire task graph.

A plan is an untrusted proposal until Python verifies task count, unique IDs,
known dependencies, allowed worker types (enforced by the schema), and acyclicity.
Validation happens before dispatch so an invalid graph starts zero workers.
"""

from __future__ import annotations

from common.schemas import ResearchPlan, ResearchRequest, ResearchTask, WorkerType


FORBIDDEN_SIDE_EFFECTS = (
    "execute shell",
    "run shell",
    "modify repository",
    "write repository",
    "delete file",
    "restart service",
)


class InvalidPlan(ValueError):
    """Non-retryable structural plan failure detected before execution."""

    pass


def offline_plan(request: ResearchRequest, gaps: list[str] | None = None) -> ResearchPlan:
    """Produce deterministic initial or targeted follow-up tasks for lessons."""

    if gaps:
        return ResearchPlan(tasks=[ResearchTask(task_id="PERF", worker_type=WorkerType.PAPERS, objective="Find evidence or limitations for performance claims")])
    if "compare" in request.question.lower():
        return ResearchPlan(tasks=[
            ResearchTask(task_id="DOCS", worker_type=WorkerType.WEB, objective="Compare documented capabilities"),
            ResearchTask(task_id="REPOS", worker_type=WorkerType.GITHUB, objective="Inspect approved public repository metadata"),
            ResearchTask(task_id="SYNTH", worker_type=WorkerType.WEB, objective="Synthesize comparison constraints", dependency_ids=["DOCS", "REPOS"]),
        ])
    return ResearchPlan(tasks=[
        ResearchTask(task_id="JAVA", worker_type=WorkerType.WEB, objective="Find Java adoption guidance"),
        ResearchTask(task_id="GITHUB", worker_type=WorkerType.GITHUB, objective="Inspect project release metadata"),
    ])


def validate_plan(plan: ResearchPlan, max_tasks: int = 8) -> None:
    """Reject unsafe or unschedulable graphs before any task is dispatched."""

    if not 1 <= max_tasks <= 20:
        raise ValueError("max_tasks must be between 1 and 20")
    if len(plan.tasks) > max_tasks:
        raise InvalidPlan("task cap exceeded")
    ids = [task.task_id for task in plan.tasks]
    if len(ids) != len(set(ids)):
        raise InvalidPlan("duplicate task ID")
    known = set(ids)
    for task in plan.tasks:
        if len(task.dependency_ids) != len(set(task.dependency_ids)):
            raise InvalidPlan(f"duplicate dependencies for task {task.task_id}")
        unknown = set(task.dependency_ids) - known
        if unknown:
            raise InvalidPlan(f"unknown dependencies: {sorted(unknown)}")
        if task.task_id in task.dependency_ids:
            raise InvalidPlan("self dependency")
        objective = " ".join(task.objective.casefold().split())
        if any(marker in objective for marker in FORBIDDEN_SIDE_EFFECTS):
            raise InvalidPlan(f"task {task.task_id} requests an out-of-scope side effect")
    visiting: set[str] = set()
    visited: set[str] = set()
    by_id = {task.task_id: task for task in plan.tasks}

    def visit(task_id: str) -> None:
        # Depth-first traversal distinguishes a cycle in the current path from a
        # dependency that was already checked in another branch.
        if task_id in visiting:
            raise InvalidPlan("dependency cycle")
        if task_id in visited:
            return
        visiting.add(task_id)
        for dependency in by_id[task_id].dependency_ids:
            visit(dependency)
        visiting.remove(task_id)
        visited.add(task_id)

    for task_id in ids:
        visit(task_id)
