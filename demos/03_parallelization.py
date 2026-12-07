"""Teach concurrent independent work, timeouts, partial success, and voting.

The 2/4/6-second durations are illustrative and scaled for quick classroom runs.
Printed measurements are actual scaled wall time. One run can demonstrate the
critical path, but it cannot establish a P95 latency statistic.
"""

from __future__ import annotations

import argparse
import asyncio
import math
import sys
import time
from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.cli import add_mode_flags, selected_mode
from common.schemas import ExecutionMode


class WorkerStatus(StrEnum):
    SUCCESS = "success"
    TIMEOUT = "timeout"
    FAILED = "failed"


@dataclass(frozen=True)
class WorkerSpec:
    name: str
    illustrative_seconds: float
    timeout_seconds: float | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("worker name must not be blank")
        if not math.isfinite(self.illustrative_seconds) or self.illustrative_seconds < 0:
            raise ValueError("worker duration must be a finite non-negative number")
        if self.timeout_seconds is not None and (
            not math.isfinite(self.timeout_seconds) or self.timeout_seconds <= 0
        ):
            raise ValueError("worker timeout must be a finite positive number")


@dataclass(frozen=True)
class WorkerResult:
    name: str
    status: WorkerStatus
    finding: str | None
    elapsed_seconds: float
    error_code: str | None = None


@dataclass(frozen=True)
class TimingComparison:
    sequential_seconds: float
    parallel_seconds: float
    sequential_results: tuple[WorkerResult, ...]
    parallel_results: tuple[WorkerResult, ...]


@dataclass
class ConcurrencyTracker:
    active: int = 0
    peak: int = 0

    def entered(self) -> None:
        self.active += 1
        self.peak = max(self.peak, self.active)

    def exited(self) -> None:
        self.active -= 1


def parse_time_scale(value: str) -> float:
    """Keep classroom acceleration finite, positive, and reasonably bounded."""

    try:
        scale = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("time scale must be a number") from exc
    if not math.isfinite(scale) or not 0.01 <= scale <= 1:
        raise argparse.ArgumentTypeError("time scale must be between 0.01 and 1")
    return scale


async def simulated_io_worker(
    spec: WorkerSpec,
    scale: float,
    tracker: ConcurrencyTracker | None = None,
) -> str:
    """Simulate independent I/O; cancellation intentionally propagates."""

    if tracker is not None:
        tracker.entered()
    try:
        await asyncio.sleep(spec.illustrative_seconds * scale)
        return f"{spec.name} synthetic finding"
    finally:
        if tracker is not None:
            tracker.exited()


async def execute_worker(
    spec: WorkerSpec,
    scale: float,
    semaphore: asyncio.Semaphore,
    tracker: ConcurrencyTracker | None = None,
) -> WorkerResult:
    """Return timeout/failure as data while never converting cancellation to success."""

    started = time.perf_counter()
    try:
        async with semaphore:
            operation = simulated_io_worker(spec, scale, tracker)
            if spec.timeout_seconds is None:
                finding = await operation
            else:
                finding = await asyncio.wait_for(
                    operation,
                    timeout=spec.timeout_seconds * scale,
                )
        return WorkerResult(
            name=spec.name,
            status=WorkerStatus.SUCCESS,
            finding=finding,
            elapsed_seconds=time.perf_counter() - started,
        )
    except asyncio.CancelledError:
        raise
    except TimeoutError:
        return WorkerResult(
            name=spec.name,
            status=WorkerStatus.TIMEOUT,
            finding=None,
            elapsed_seconds=time.perf_counter() - started,
            error_code="operation_timeout",
        )
    except Exception:
        # A real application logs correlated diagnostics privately. Public results
        # expose a stable code rather than raw exception or provider content.
        return WorkerResult(
            name=spec.name,
            status=WorkerStatus.FAILED,
            finding=None,
            elapsed_seconds=time.perf_counter() - started,
            error_code="worker_failure",
        )


async def run_workers(
    specs: tuple[WorkerSpec, ...],
    scale: float,
    max_concurrency: int,
    *,
    concurrent: bool,
    tracker: ConcurrencyTracker | None = None,
) -> tuple[WorkerResult, ...]:
    if not 1 <= max_concurrency <= 8:
        raise ValueError("max_concurrency must be between 1 and 8")
    semaphore = asyncio.Semaphore(max_concurrency)
    if not concurrent:
        results = [
            await execute_worker(spec, scale, semaphore, tracker)
            for spec in specs
        ]
        return tuple(results)

    # Each task converts ordinary worker failure to a typed result. CancelledError
    # remains exceptional, so parent cancellation is never reported as success.
    return tuple(
        await asyncio.gather(
            *(execute_worker(spec, scale, semaphore, tracker) for spec in specs)
        )
    )


async def compare_timings(scale: float) -> TimingComparison:
    specs = (
        WorkerSpec("web", 2),
        WorkerSpec("github", 4),
        WorkerSpec("papers", 6),
    )
    started = time.perf_counter()
    sequential_results = await run_workers(specs, scale, 3, concurrent=False)
    sequential_seconds = time.perf_counter() - started

    started = time.perf_counter()
    parallel_results = await run_workers(specs, scale, 3, concurrent=True)
    parallel_seconds = time.perf_counter() - started
    return TimingComparison(
        sequential_seconds=sequential_seconds,
        parallel_seconds=parallel_seconds,
        sequential_results=sequential_results,
        parallel_results=parallel_results,
    )


async def partial_success_example(scale: float) -> tuple[WorkerResult, ...]:
    specs = (
        WorkerSpec("web", 1, timeout_seconds=5),
        WorkerSpec("github", 6, timeout_seconds=5),
        WorkerSpec("papers", 1, timeout_seconds=5),
    )
    return await run_workers(specs, scale, max_concurrency=2, concurrent=True)


def reconcile_votes(votes: tuple[str, ...]) -> str:
    """Summarize repeated judgments without erasing minority positions."""

    if not votes:
        raise ValueError("at least one vote is required")
    normalized = tuple(vote.strip().casefold() for vote in votes)
    if any(not vote for vote in normalized):
        raise ValueError("votes must not be blank")
    counts = Counter(normalized)
    distribution = ", ".join(f"{vote}={count}" for vote, count in sorted(counts.items()))
    disagreement = "yes" if len(counts) > 1 else "no"
    return f"distribution: {distribution}; disagreement preserved: {disagreement}"


def display(
    timing: TimingComparison,
    partial: tuple[WorkerResult, ...],
    scale: float,
) -> None:
    print("OFFLINE / SIMULATED")
    print("Pattern: Parallelization - sectioning and voting")
    print("Business problem: independent security, correctness, and performance PR reviews")
    print("Research analogy: independent web, GitHub, and papers evidence workers")
    print("Control owner: Python schedules, bounds, aggregates, and preserves failures")
    print(f"Time scale: {scale} (simulated delays only)")
    print("Illustrative unscaled expectation: 12s sequential vs 6s parallel, plus overhead")
    print(
        "Actual scaled elapsed: "
        f"sequential={timing.sequential_seconds:.4f}s, "
        f"parallel={timing.parallel_seconds:.4f}s"
    )
    print("Parallel sectioning results:")
    for result in timing.parallel_results:
        print(f"- {result.name}: {result.status.value}; {result.finding}")

    print("\nInjected timeout with semaphore limit 2:")
    for result in partial:
        detail = result.finding if result.finding is not None else result.error_code
        print(f"- {result.name}: {result.status.value}; {detail}")

    votes = ("adopt", "pilot", "pilot")
    print(f"\nVoting judgments: {list(votes)}")
    print(f"Reconciliation: {reconcile_votes(votes)}; human merge review remains responsible")
    print("Benefit: independent I/O can reduce the critical path toward the longest worker.")
    print("Limitation: parallelism is not necessarily cheaper and may increase contention.")
    print(
        "Operational risks: application/provider rate limits, resource contention, "
        "partial failure, cancellation, and correlated model blind spots."
    )
    print("P95 note: the 95th percentile requires enough repeated observations; this run is not P95.")
    print("Takeaway: parallelize only independent work, bound it, and preserve disagreement and failure.")


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    add_mode_flags(parser)
    parser.add_argument(
        "--time-scale",
        type=parse_time_scale,
        default=0.02,
        help="scale simulated delays to [0.01, 1]; default: 0.02",
    )
    args = parser.parse_args()
    mode = selected_mode(args)
    if mode != ExecutionMode.OFFLINE:
        raise RuntimeError(
            "this scheduling lesson uses simulated I/O only; run it with --offline"
        )
    timing = await compare_timings(args.time_scale)
    partial = await partial_success_example(args.time_scale)
    display(timing, partial, args.time_scale)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (RuntimeError, ValueError) as exc:
        raise SystemExit(f"error: {exc}") from None
