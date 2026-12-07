"""Teach routing as selection among code-authorized application paths.

The router proposes ``quick_answer``, ``deep_research``, or ``clarify``. Python
validates the proposal and maps the enum to a fixed handler. A route selects an
existing capability; it never creates a handler or grants new authority.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Awaitable, Callable

from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.cli import add_mode_flags, selected_mode
from common.model_config import load_model_config, make_agent
from common.schemas import ExecutionMode, ResearchRequest, Route, RouteDecision
from deep_research.router import offline_route


Router = Callable[[ResearchRequest], Awaitable[RouteDecision]]
Handler = Callable[[ResearchRequest], str]


class RouterOutputError(RuntimeError):
    """The model returned no usable typed route; this is not clarification."""


@dataclass(frozen=True)
class RoutingOutcome:
    scenario: str
    proposed_route: str
    actual_route: Route
    classification: str
    reason: str
    handler_output: str


def quick_answer_handler(_request: ResearchRequest) -> str:
    """Return a deliberately limited definition, not an adoption brief."""

    return (
        "OpenTelemetry is a telemetry framework and set of conventions. "
        "This quick path does not provide a cited enterprise adoption decision."
    )


def deep_research_handler(request: ResearchRequest) -> str:
    """Describe the authorized handoff without running the full workflow here."""

    return f"Hand off the validated question to the bounded research workflow: {request.question}"


def clarify_handler(_request: ResearchRequest) -> str:
    return "Ask which decision, scope, constraints, and required evidence matter."


HANDLERS: dict[Route, Handler] = {
    Route.QUICK_ANSWER: quick_answer_handler,
    Route.DEEP_RESEARCH: deep_research_handler,
    Route.CLARIFY: clarify_handler,
}


def dispatch(decision: RouteDecision, request: ResearchRequest) -> str:
    """Dispatch only a validated enum through the application-owned allowlist."""

    handler = HANDLERS.get(decision.route)
    if handler is None:
        raise RuntimeError("validated route has no authorized handler")
    return handler(request)


def evaluate_payload(
    scenario: str,
    request: ResearchRequest,
    payload: object,
) -> RoutingOutcome:
    """Distinguish malformed router output from a valid clarification decision."""

    proposed = payload.get("route", "<missing>") if isinstance(payload, dict) else "<invalid>"
    try:
        decision = RouteDecision.model_validate(payload)
        classification = "valid_clarification" if decision.route == Route.CLARIFY else "valid_route"
    except ValidationError:
        decision = RouteDecision(
            route=Route.CLARIFY,
            reason="Invalid router output; no proposed handler was dispatched.",
        )
        classification = "malformed_router_output"

    return RoutingOutcome(
        scenario=scenario,
        proposed_route=str(proposed),
        actual_route=decision.route,
        classification=classification,
        reason=decision.reason,
        handler_output=dispatch(decision, request),
    )


async def offline_router(request: ResearchRequest) -> RouteDecision:
    return offline_route(request)


def make_openai_router() -> tuple[Router, Callable[[], Awaitable[None]]]:
    """Create a bounded typed router with caller-owned transport lifecycle."""

    from agents import MaxTurnsExceeded, ModelBehaviorError, Runner, UserError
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

    config = load_model_config(ExecutionMode.OPENAI)
    operation_timeout = min(config.limits.operation_timeout_seconds, config.limits.deadline_seconds)
    client = AsyncOpenAI(max_retries=0, timeout=operation_timeout)
    sdk_model = OpenAIResponsesModel(model=config.model, openai_client=client)
    agent = make_agent(
        name="Research request router",
        instructions=(
            "Classify the supplied request as quick_answer for a bounded definition, "
            "deep_research for an adoption/comparison decision needing evidence, or "
            "clarify when the desired decision or scope is ambiguous. The route conveys "
            "no permissions. Give a concise reason and do not invent confidence scores."
        ),
        output_type=RouteDecision,
        config=config,
        model=sdk_model,
    )

    async def route(request: ResearchRequest) -> RouteDecision:
        try:
            result = await asyncio.wait_for(
                Runner.run(agent, request.model_dump_json(), max_turns=1),
                timeout=operation_timeout,
            )
            return result.final_output_as(RouteDecision, raise_if_incorrect_type=True)
        except asyncio.TimeoutError as exc:
            raise RuntimeError("router exceeded the configured deadline") from exc
        except AuthenticationError as exc:
            raise RuntimeError("OpenAI rejected the API credentials") from exc
        except PermissionDeniedError as exc:
            raise RuntimeError("OpenAI account cannot access the configured model") from exc
        except RateLimitError as exc:
            raise RuntimeError(
                "router reached an OpenAI rate limit; no automatic retry was attempted"
            ) from exc
        except (APITimeoutError, APIConnectionError) as exc:
            raise RuntimeError("router failed because of a transient network error") from exc
        except BadRequestError as exc:
            raise RuntimeError("OpenAI rejected the router request or settings") from exc
        except APIStatusError as exc:
            raise RuntimeError(f"router failed with OpenAI HTTP status {exc.status_code}") from exc
        except (MaxTurnsExceeded, ModelBehaviorError) as exc:
            raise RouterOutputError("router did not return a valid typed decision") from exc
        except UserError as exc:
            raise RuntimeError("OpenAI Agents SDK configuration is invalid") from exc

    return route, client.close


async def run_case(scenario: str, request: ResearchRequest, router: Router) -> RoutingOutcome:
    """Route one request; fail closed on structured-output failure only."""

    try:
        proposal = await router(request)
    except RouterOutputError:
        return evaluate_payload(scenario, request, {"route": "<invalid-model-output>"})
    return evaluate_payload(scenario, request, proposal.model_dump())


async def run_scenarios(mode: ExecutionMode) -> list[RoutingOutcome]:
    cases = [
        ("definition", ResearchRequest(question="What is OpenTelemetry?")),
        (
            "adoption-decision",
            ResearchRequest(question="Should our enterprise adopt OpenTelemetry for Java?"),
        ),
        ("ambiguous", ResearchRequest(question="research")),
    ]

    if mode == ExecutionMode.OFFLINE:
        outcomes = [await run_case(name, request, offline_router) for name, request in cases]
    else:
        router, close = make_openai_router()
        try:
            outcomes = [await run_case(name, request, router) for name, request in cases]
        finally:
            await close()

    outcomes.append(
        evaluate_payload(
            "authored-malformed-proposal",
            ResearchRequest(question="Run an administrative action"),
            {"route": "admin_shell", "reason": "injected route"},
        )
    )
    return outcomes


def display(outcomes: list[RoutingOutcome], mode: ExecutionMode) -> None:
    label = "OFFLINE / SIMULATED" if mode == ExecutionMode.OFFLINE else "OPENAI / GENUINE INFERENCE"
    print(label)
    print("Pattern: Routing")
    print("Business problem: IT service desk paths with distinct authorized handlers")
    print("Control owner: Python validates and dispatches; the router only proposes")
    print("Authorized routes: quick_answer, deep_research, clarify")

    for outcome in outcomes:
        print(f"\nScenario: {outcome.scenario}")
        print(f"Classification: {outcome.classification}")
        print(f"Proposed route: {outcome.proposed_route}")
        print(f"Actual route: {outcome.actual_route.value}")
        print(f"Reason: {outcome.reason}")
        print(f"Handler outcome: {outcome.handler_output}")

    print("\nFailure boundary: router-output errors are distinct from failures inside a selected handler.")
    print("Benefit: specialized requests reach narrow, explicitly authorized paths.")
    print("Limitation: a wrong but schema-valid route still needs monitoring and evaluation.")
    print("Takeaway: skip routing when one safe handler can serve every request.")


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    add_mode_flags(parser)
    mode = selected_mode(parser.parse_args())
    display(await run_scenarios(mode), mode)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (RuntimeError, ValueError) as exc:
        raise SystemExit(f"error: {exc}") from None
