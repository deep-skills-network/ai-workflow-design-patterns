"""Teach a bounded agent loop using application-defined read-only fixture tools.

Offline mode runs a scripted observation/decision/action loop and a cap-hit case.
Paid mode lets the model choose subsequent authorized tools. Python owns tool
definitions, parameter policy, tool/turn caps, the deadline, and stopping.
"""

from __future__ import annotations

import argparse
import asyncio
import re
import sys
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.cli import add_mode_flags, selected_mode
from common.model_config import load_model_config, make_agent
from common.runtime import BudgetExceeded, RuntimeBudget
from common.schemas import ExecutionMode, RuntimeCounters, RuntimeLimits


QUESTION = "Investigate Java OpenTelemetry adoption constraints."


class ToolName(StrEnum):
    SEARCH_DOCS = "search_docs"
    SEARCH_GITHUB = "search_github"


class StrictLessonModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SearchQuery(StrictLessonModel):
    query: str = Field(min_length=3, max_length=200)

    @model_validator(mode="after")
    def authorize_query(self) -> "SearchQuery":
        lowered = self.query.casefold()
        if any(ord(character) < 32 for character in self.query):
            raise ValueError("control characters are not allowed")
        if "://" in lowered or "/" in self.query or "\\" in self.query:
            raise ValueError("URLs and filesystem-like paths are not allowed")
        if re.search(r"\b(secret|password|token|credential|api[_ -]?key)\b", lowered):
            raise ValueError("credential-related searches are not allowed")
        return self


class ToolObservation(StrictLessonModel):
    tool: ToolName
    source: str = Field(pattern=r"^fixture://[a-z0-9_-]+$")
    finding: str = Field(min_length=1, max_length=1000)
    limitation: str = Field(min_length=1, max_length=500)


class ScriptedDecision(StrictLessonModel):
    action: Literal["tool", "final"]
    tool: ToolName | None = None
    query: str | None = Field(default=None, max_length=200)
    conclusion: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def fields_match_action(self) -> "ScriptedDecision":
        if self.action == "tool" and (self.tool is None or self.query is None):
            raise ValueError("tool decisions require tool and query")
        if self.action == "final" and not self.conclusion:
            raise ValueError("final decisions require a conclusion")
        return self


@dataclass(frozen=True)
class AgentOutcome:
    scenario: str
    status: str
    reason: str
    observations: tuple[ToolObservation, ...]
    final_text: str
    counters: RuntimeCounters
    simulated: bool


class ToolAuthorizationError(RuntimeError):
    """A model-proposed tool argument failed application policy."""


def validate_query(query: str) -> str:
    try:
        return SearchQuery(query=query).query
    except ValidationError as exc:
        raise ToolAuthorizationError("tool query rejected by application policy") from exc


def search_docs_fixture(query: str) -> ToolObservation:
    """Search one authored documentation fixture; no URL or filesystem access."""

    validate_query(query)
    return ToolObservation(
        tool=ToolName.SEARCH_DOCS,
        source="fixture://docs",
        finding="Synthetic guidance recommends evaluation on representative Java services.",
        limitation="Authored teaching fixture; not real OpenTelemetry documentation.",
    )


def search_github_fixture(query: str) -> ToolObservation:
    """Search one authored repository fixture; no GitHub network request or writes."""

    validate_query(query)
    return ToolObservation(
        tool=ToolName.SEARCH_GITHUB,
        source="fixture://github",
        finding="Synthetic repository metadata shows release information needs version review.",
        limitation="Authored metadata fixture; popularity and releases do not prove fitness.",
    )


AUTHORIZED_TOOLS = {
    ToolName.SEARCH_DOCS: search_docs_fixture,
    ToolName.SEARCH_GITHUB: search_github_fixture,
}


def execute_authorized_tool(
    tool: ToolName,
    query: str,
    budget: RuntimeBudget,
) -> ToolObservation:
    """Count before dispatch and execute only a fixed read-only callable."""

    budget.count_tool_call()
    handler = AUTHORIZED_TOOLS.get(tool)
    if handler is None:
        raise ToolAuthorizationError("tool is not authorized")
    return handler(query)


def scripted_success_decisions() -> tuple[ScriptedDecision, ...]:
    return (
        ScriptedDecision(
            action="tool",
            tool=ToolName.SEARCH_DOCS,
            query="Java instrumentation adoption constraints",
        ),
        ScriptedDecision(
            action="tool",
            tool=ToolName.SEARCH_GITHUB,
            query="OpenTelemetry Java release metadata",
        ),
        ScriptedDecision(
            action="final",
            conclusion=(
                "The synthetic observations support a representative pilot and version review; "
                "they do not determine enterprise adoption."
            ),
        ),
    )


def run_scripted_loop(
    scenario: str,
    decisions: tuple[ScriptedDecision, ...],
    limits: RuntimeLimits,
) -> AgentOutcome:
    """Run deterministic model-like decisions through real application controls."""

    budget = RuntimeBudget(limits)
    observations: list[ToolObservation] = []
    for decision in decisions:
        if budget.counters.sdk_turns >= limits.max_agent_turns:
            return AgentOutcome(
                scenario,
                "partial",
                "simulated turn cap reached",
                tuple(observations),
                "Partial findings only; the scripted loop reached its turn cap.",
                budget.counters,
                True,
            )
        budget.require_time()
        budget.counters.sdk_turns += 1
        if decision.action == "final":
            return AgentOutcome(
                scenario,
                "completed",
                "scripted final decision",
                tuple(observations),
                decision.conclusion or "",
                budget.counters,
                True,
            )
        try:
            observation = execute_authorized_tool(
                decision.tool,
                decision.query or "",
                budget,
            )
        except BudgetExceeded:
            return AgentOutcome(
                scenario,
                "partial",
                "simulated tool-call cap reached",
                tuple(observations),
                "Partial findings only; no additional tool call was authorized.",
                budget.counters,
                True,
            )
        observations.append(observation)

    return AgentOutcome(
        scenario,
        "partial",
        "script ended without a final decision",
        tuple(observations),
        "Partial findings only; no final decision was provided.",
        budget.counters,
        True,
    )


async def run_paid_agent(mode: ExecutionMode) -> AgentOutcome:
    """Run genuine SDK inference with bounded read-only fixture tools."""

    from agents import MaxTurnsExceeded, ModelBehaviorError, Runner, UserError, function_tool
    from agents.models.openai_responses import OpenAIResponsesModel
    from openai import (
        APIConnectionError,
        APIStatusError,
        APITimeoutError,
        AsyncOpenAI,
        AuthenticationError,
        BadRequestError,
        PermissionDeniedError,
        RateLimitError,
    )

    config = load_model_config(mode)
    budget = RuntimeBudget(config.limits)
    observations: list[ToolObservation] = []
    operation_timeout = min(
        config.limits.operation_timeout_seconds,
        config.limits.deadline_seconds,
    )
    client = AsyncOpenAI(max_retries=0, timeout=operation_timeout)

    @function_tool(
        name_override="search_docs",
        failure_error_function=None,
        strict_mode=True,
    )
    def search_docs(query: str) -> str:
        """Search an authorized synthetic documentation fixture using bounded terms."""

        observation = execute_authorized_tool(ToolName.SEARCH_DOCS, query, budget)
        observations.append(observation)
        return observation.model_dump_json()

    @function_tool(
        name_override="search_github",
        failure_error_function=None,
        strict_mode=True,
    )
    def search_github(query: str) -> str:
        """Search authorized synthetic repository metadata using bounded terms."""

        observation = execute_authorized_tool(ToolName.SEARCH_GITHUB, query, budget)
        observations.append(observation)
        return observation.model_dump_json()

    try:
        sdk_model = OpenAIResponsesModel(model=config.model, openai_client=client)
        agent = make_agent(
            name="Bounded read-only investigator",
            instructions=(
                "Investigate the question adaptively. Choose subsequent tools based on prior "
                "observations. Use only the supplied fixture tools, never request URLs, paths, "
                "credentials, writes, shell access, restarts, or rollback. Distinguish synthetic "
                "findings from real evidence and return honest gaps. A fixed answer without a "
                "tool is allowed when no tool is needed."
            ),
            tools=[search_docs, search_github],
            config=config,
            model=sdk_model,
        )
        try:
            result = await asyncio.wait_for(
                Runner.run(agent, QUESTION, max_turns=config.limits.max_agent_turns),
                timeout=config.limits.deadline_seconds,
            )
            counters = budget.counters
            counters.sdk_turns = len(result.raw_responses)
            counters.model_requests = sum(
                response.usage.requests for response in result.raw_responses
            )
            counters.input_tokens = sum(
                response.usage.input_tokens for response in result.raw_responses
            )
            counters.output_tokens = sum(
                response.usage.output_tokens for response in result.raw_responses
            )
            counters.cached_input_tokens = sum(
                response.usage.input_tokens_details.cached_tokens
                for response in result.raw_responses
                if response.usage.input_tokens_details is not None
            )
            return AgentOutcome(
                "genuine-model-choice",
                "completed",
                "model returned within application bounds",
                tuple(observations),
                str(result.final_output),
                counters,
                False,
            )
        except MaxTurnsExceeded:
            budget.counters.sdk_turns = config.limits.max_agent_turns
            return AgentOutcome(
                "genuine-model-choice",
                "partial",
                "actual SDK turn limit reached",
                tuple(observations),
                "Partial findings only; the model did not finish within the turn cap.",
                budget.counters,
                False,
            )
        except BudgetExceeded:
            return AgentOutcome(
                "genuine-model-choice",
                "partial",
                "application tool-call or deadline budget reached",
                tuple(observations),
                "Partial findings only; the application denied additional work.",
                budget.counters,
                False,
            )
        except ToolAuthorizationError:
            return AgentOutcome(
                "genuine-model-choice",
                "partial",
                "model proposed unauthorized tool arguments",
                tuple(observations),
                "Partial findings only; an unsafe tool proposal was rejected.",
                budget.counters,
                False,
            )
        except asyncio.TimeoutError as exc:
            raise RuntimeError("agent exceeded the configured overall deadline") from exc
        except AuthenticationError as exc:
            raise RuntimeError("OpenAI rejected the API credentials") from exc
        except PermissionDeniedError as exc:
            raise RuntimeError("OpenAI account cannot access the configured model") from exc
        except RateLimitError as exc:
            raise RuntimeError(
                "OpenAI rate limit reached; no automatic retry was attempted"
            ) from exc
        except (APITimeoutError, APIConnectionError) as exc:
            raise RuntimeError("OpenAI request failed because of a transient network error") from exc
        except BadRequestError as exc:
            raise RuntimeError("OpenAI rejected the agent request or settings") from exc
        except APIStatusError as exc:
            raise RuntimeError(f"OpenAI request failed with HTTP status {exc.status_code}") from exc
        except ModelBehaviorError as exc:
            raise RuntimeError("model produced invalid tool or output behavior") from exc
        except UserError as exc:
            raise RuntimeError("OpenAI Agents SDK configuration is invalid") from exc
    finally:
        await client.close()


def display(outcome: AgentOutcome) -> None:
    mode = "OFFLINE / SIMULATED" if outcome.simulated else "OPENAI / GENUINE INFERENCE"
    print(f"\nScenario: {outcome.scenario}")
    print(f"Mode: {mode}")
    print(f"Status: {outcome.status}")
    print(f"Stop reason: {outcome.reason}")
    print("Observations:")
    if not outcome.observations:
        print("- none")
    for observation in outcome.observations:
        print(
            f"- {observation.tool.value}: {observation.finding} "
            f"[{observation.source}; {observation.limitation}]"
        )
    print(f"Final text: {outcome.final_text}")
    print(
        "Counters: "
        f"turns={outcome.counters.sdk_turns}, "
        f"tool_calls={outcome.counters.tool_calls}, "
        f"model_requests={outcome.counters.model_requests}"
    )


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    add_mode_flags(parser)
    mode = selected_mode(parser.parse_args())

    print("Pattern: Bounded agent loop")
    print("Business problem: read-only incident investigation without restart, rollback, or changes")
    print("Research question: " + QUESTION)
    print("Control owner: model proposes adaptive next steps; Python owns tools, policy, and termination")
    print("Authorized tools: search_docs and search_github over synthetic fixtures only")

    if mode == ExecutionMode.OFFLINE:
        success = run_scripted_loop(
            "scripted-adaptive-success",
            scripted_success_decisions(),
            RuntimeLimits(max_agent_turns=5, max_tool_calls=4),
        )
        cap_decisions = scripted_success_decisions()[:-1] + (
            ScriptedDecision(
                action="tool",
                tool=ToolName.SEARCH_DOCS,
                query="additional Java adoption constraints",
            ),
        )
        capped = run_scripted_loop(
            "scripted-tool-cap",
            cap_decisions,
            RuntimeLimits(max_agent_turns=5, max_tool_calls=2),
        )
        display(success)
        display(capped)
    else:
        display(await run_paid_agent(mode))

    print("\nBenefit: model-directed read-only investigation can adapt to observations.")
    print("Limitation: behavior is nondeterministic and harder to test than a fixed workflow.")
    print("Takeaway: use a fixed workflow when steps are stable or actions are consequential.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (RuntimeError, ValueError) as exc:
        raise SystemExit(f"error: {exc}") from None
