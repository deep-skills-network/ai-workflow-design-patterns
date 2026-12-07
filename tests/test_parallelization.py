"""Parallelization tests cover timing, limits, partial failure, and cancellation."""

from __future__ import annotations

import asyncio
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


def load_demo():
    path = ROOT / "demos/03_parallelization.py"
    spec = importlib.util.spec_from_file_location("parallelization_demo", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.asyncio
async def test_parallel_run_is_faster_for_independent_workers() -> None:
    demo = load_demo()
    timing = await demo.compare_timings(0.01)
    assert timing.parallel_seconds < timing.sequential_seconds
    assert all(result.status == demo.WorkerStatus.SUCCESS for result in timing.parallel_results)


@pytest.mark.asyncio
async def test_timeout_preserves_two_successful_results() -> None:
    demo = load_demo()
    results = await demo.partial_success_example(0.01)
    by_name = {result.name: result for result in results}
    assert by_name["web"].status == demo.WorkerStatus.SUCCESS
    assert by_name["papers"].status == demo.WorkerStatus.SUCCESS
    assert by_name["github"].status == demo.WorkerStatus.TIMEOUT
    assert by_name["github"].finding is None
    assert by_name["github"].error_code == "operation_timeout"


@pytest.mark.asyncio
async def test_semaphore_enforces_concurrency_limit() -> None:
    demo = load_demo()
    tracker = demo.ConcurrencyTracker()
    specs = tuple(demo.WorkerSpec(f"worker-{index}", 1) for index in range(5))
    results = await demo.run_workers(
        specs,
        scale=0.01,
        max_concurrency=2,
        concurrent=True,
        tracker=tracker,
    )
    assert all(result.status == demo.WorkerStatus.SUCCESS for result in results)
    assert tracker.peak == 2
    assert tracker.active == 0


@pytest.mark.asyncio
async def test_cancellation_is_not_converted_to_worker_result() -> None:
    demo = load_demo()
    task = asyncio.create_task(
        demo.execute_worker(
            demo.WorkerSpec("cancelled-worker", 10),
            scale=0.1,
            semaphore=asyncio.Semaphore(1),
        )
    )
    await asyncio.sleep(0)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.mark.parametrize(
    "value", ["0", "0.002", "-1", "nan", "inf", "1.1", "not-a-number"]
)
def test_time_scale_rejects_unsafe_values(value: str) -> None:
    demo = load_demo()
    with pytest.raises(Exception):
        demo.parse_time_scale(value)


def test_voting_preserves_disagreement() -> None:
    demo = load_demo()
    result = demo.reconcile_votes(("adopt", "pilot", "pilot"))
    assert "adopt=1" in result
    assert "pilot=2" in result
    assert "disagreement preserved: yes" in result


def test_parallelization_cli_reports_measured_and_partial_results() -> None:
    completed = subprocess.run(
        [
            sys.executable,
            "demos/03_parallelization.py",
            "--offline",
            "--time-scale",
            "0.01",
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
        timeout=10,
    )
    assert completed.returncode == 0, completed.stderr
    output = completed.stdout
    assert "Illustrative unscaled expectation" in output
    assert "Actual scaled elapsed" in output
    assert "github: timeout; operation_timeout" in output
    assert output.count(": success;") >= 5
    assert "disagreement preserved: yes" in output
    assert "this run is not P95" in output


def test_paid_mode_is_rejected_instead_of_silently_simulated() -> None:
    completed = subprocess.run(
        [sys.executable, "demos/03_parallelization.py", "--openai"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
        timeout=10,
    )
    assert completed.returncode != 0
    assert "uses simulated I/O only" in completed.stderr
