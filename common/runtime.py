"""Application-owned deadlines, counters, timeouts, and cost estimates.

These controls sit outside model prompts because a model cannot reliably enforce
its own request, tool, or time budget. Monotonic time is used for elapsed runtime;
portable UTC deadline metadata belongs in checkpointed state.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field

from common.schemas import RuntimeCounters, RuntimeLimits


class BudgetExceeded(RuntimeError):
    """A deterministic stop signal, not a transient provider failure."""

    pass


@dataclass
class RuntimeBudget:
    """Count work before dispatch and bound awaits by the remaining deadline."""

    limits: RuntimeLimits
    counters: RuntimeCounters = field(default_factory=RuntimeCounters)
    started: float = field(default_factory=time.monotonic)

    def remaining_seconds(self) -> float:
        return max(0.0, self.limits.deadline_seconds - (time.monotonic() - self.started))

    def require_time(self) -> None:
        if self.remaining_seconds() <= 0:
            raise BudgetExceeded("overall deadline exhausted")

    def count_model_request(self) -> None:
        self.require_time()
        if self.counters.model_requests >= self.limits.max_model_requests:
            raise BudgetExceeded("model request cap exhausted")
        self.counters.model_requests += 1

    def count_tool_call(self) -> None:
        self.require_time()
        if self.counters.tool_calls >= self.limits.max_tool_calls:
            raise BudgetExceeded("tool-call cap exhausted")
        self.counters.tool_calls += 1

    async def bounded(self, awaitable, timeout: float | None = None):
        """Apply the smaller of the operation timeout and overall time left."""

        self.require_time()
        allowed = min(timeout or self.limits.operation_timeout_seconds, self.remaining_seconds())
        return await asyncio.wait_for(awaitable, timeout=allowed)


def estimate_cost_usd(counters: RuntimeCounters) -> float | None:
    """GPT-6 Luna standard list-price estimate; not an invoice."""
    if counters.input_tokens is None or counters.output_tokens is None:
        return None
    cached = counters.cached_input_tokens or 0
    uncached = max(0, counters.input_tokens - cached)
    return uncached * 0.10 / 1_000_000 + cached * 0.01 / 1_000_000 + counters.output_tokens * 0.50 / 1_000_000

