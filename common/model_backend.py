"""Small typed boundary around genuine OpenAI Agents SDK execution.

Use-case code can depend on a typed operation rather than provider plumbing. The
offline path uses deterministic functions instead, which keeps default tests free
and makes dependency injection straightforward.
"""

from __future__ import annotations

from typing import TypeVar

from pydantic import BaseModel

from common.model_config import ModelConfig, make_agent

T = TypeVar("T", bound=BaseModel)


async def run_typed(name: str, instructions: str, prompt: str, output_type: type[T], config: ModelConfig) -> T:
    """Run one typed agent and fail if its final output violates the contract."""

    from agents import Runner
    agent = make_agent(name, instructions, output_type=output_type, config=config)
    result = await Runner.run(agent, prompt, max_turns=config.limits.max_agent_turns)
    return result.final_output
