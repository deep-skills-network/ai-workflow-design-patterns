"""Plan and scheduler tests reject unsafe graphs before worker dispatch."""

from __future__ import annotations

import asyncio
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from common.schemas import (
    ResearchPlan,
    ResearchRequest,
    ResearchTask,
    WorkerResult,
    WorkerStatus,
    WorkerType,
)
from deep_research.planner import InvalidPlan, offline_plan, validate_plan
from deep_research.workers import run_plan


ROOT = Path(__file__).resolve().parents[1]


def task(task_id: str, dependencies: list[str] | None = None, objective: str = "valid objective"):
    return ResearchTask(
        task_id=task_id,
        worker_type=WorkerType.WEB,
        objective=objective,
        dependency_ids=dependencies or [],
    )


def load_demo():
    path = ROOT / "demos/04_orchestrator_workers.py"
    spec = importlib.util.spec_from_file_location("orchestrator_workers_demo", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "plan",
    [
        ResearchPlan(tasks=[task("A"), task("A")]),
        ResearchPlan(tasks=[task("A", ["MISSING"])]),
        ResearchPlan(tasks=[task("A", ["B"]), task("B", ["A"])]),
        ResearchPlan(tasks=[task("A", ["A"])]),
        ResearchPlan(tasks=[task("A"), task("B", ["A", "A"])]),
        ResearchPlan(tasks=[task("A", objective="Execute shell commands")]),
    ],
)
def test_rejects_invalid_graphs_and_scope(plan: ResearchPlan) -> None:
    with pytest.raises(InvalidPlan):
        validate_plan(plan)


def test_different_inputs_get_different_plans() -> None:
    java = offline_plan(ResearchRequest(question="Should we adopt Java telemetry?"))
    comparison = offline_plan(ResearchRequest(question="Compare observability platforms"))
    assert java != comparison


def test_unknown_worker_rejected_by_contract() -> None:
    with pytest.raises(ValidationError):
        ResearchTask.model_validate(
            {"task_id": "X", "worker_type": "shell", "objective": "bad worker"}
        )


@pytest.mark.asyncio
async def test_scheduler_validates_before_dispatch() -> None:
    calls = 0

    async def worker(work: ResearchTask) -> WorkerResult:
        nonlocal calls
        calls += 1
        return WorkerResult(task_id=work.task_id, status=WorkerStatus.SUCCESS)

    invalid = ResearchPlan(tasks=[task("A", ["B"]), task("B", ["A"])])
    with pytest.raises(InvalidPlan):
        await run_plan(invalid, {WorkerType.WEB.value: worker})
    assert calls == 0


@pytest.mark.asyncio
async def test_missing_worker_registration_is_rejected_before_dispatch() -> None:
    calls = 0

    async def worker(work: ResearchTask) -> WorkerResult:
        nonlocal calls
        calls += 1
        return WorkerResult(task_id=work.task_id, status=WorkerStatus.SUCCESS)

    plan = ResearchPlan(
        tasks=[
            ResearchTask(
                task_id="GITHUB",
                worker_type=WorkerType.GITHUB,
                objective="Inspect approved metadata",
            )
        ]
    )
    with pytest.raises(ValueError, match="no authorized implementation"):
        await run_plan(plan, {WorkerType.WEB.value: worker})
    assert calls == 0


@pytest.mark.asyncio
async def test_failed_prerequisite_blocks_dependent_without_dispatch() -> None:
    dispatched: list[str] = []

    async def worker(work: ResearchTask) -> WorkerResult:
        dispatched.append(work.task_id)
        return WorkerResult(
            task_id=work.task_id,
            status=WorkerStatus.FAILED,
            error_code="synthetic_failure",
        )

    plan = ResearchPlan(tasks=[task("A"), task("B", ["A"])])
    results = await run_plan(plan, {WorkerType.WEB.value: worker})
    assert dispatched == ["A"]
    assert [result.status for result in results] == [WorkerStatus.FAILED, WorkerStatus.BLOCKED]


@pytest.mark.asyncio
async def test_worker_cannot_return_result_for_another_task() -> None:
    async def wrong_result(_work: ResearchTask) -> WorkerResult:
        return WorkerResult(task_id="OTHER", status=WorkerStatus.SUCCESS)

    results = await run_plan(
        ResearchPlan(tasks=[task("A")]),
        {WorkerType.WEB.value: wrong_result},
    )
    assert results[0].task_id == "A"
    assert results[0].status == WorkerStatus.FAILED
    assert results[0].error_code == "invalid_worker_result"


def test_demo_executes_dependencies_and_rejects_invalid_plans() -> None:
    demo = load_demo()
    plan, results, recorder = asyncio.run(
        demo.execute_valid_plan("Compare two observability platforms")
    )
    assert demo.synthesize_results(plan, results) == "success=3"
    assert recorder.peak_active == 2
    assert recorder.events.index("start:SYNTH") > recorder.events.index("end:DOCS")
    assert recorder.events.index("start:SYNTH") > recorder.events.index("end:REPOS")
    assert all("dispatched tasks=0" in message for message in demo.invalid_plan_rejections())


def test_orchestrator_cli_shows_dynamic_plans_and_blocking() -> None:
    completed = subprocess.run(
        [sys.executable, "demos/04_orchestrator_workers.py", "--offline"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
        timeout=10,
    )
    assert completed.returncode == 0, completed.stderr
    output = completed.stdout
    assert "Should we adopt Java instrumentation?" in output
    assert "Compare two observability platforms" in output
    assert "Peak concurrent workers: 2" in output
    assert "SYNTH: blocked" in output
    assert output.count("dispatched tasks=0") == 2
    assert "no repository writes" in output.lower()


def test_paid_mode_is_not_silently_simulated() -> None:
    completed = subprocess.run(
        [sys.executable, "demos/04_orchestrator_workers.py", "--openai"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
        timeout=10,
    )
    assert completed.returncode != 0
    assert "deterministic plans only" in completed.stderr
