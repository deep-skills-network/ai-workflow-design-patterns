"""Classify a request without granting authority to the selected path.

The router proposes `quick_answer`, `deep_research`, or `clarify`. Python owns the
fixed handler mapping. Malformed structured output becomes clarification, which is
different from a valid handler later failing during its own work.
"""

from __future__ import annotations

from pydantic import ValidationError

from common.schemas import ResearchRequest, Route, RouteDecision


def offline_route(request: ResearchRequest) -> RouteDecision:
    """Return a deterministic teaching route without model or network access."""

    question = request.question.lower()
    if question in {"help", "research"}:
        return RouteDecision(route=Route.CLARIFY, reason="The requested outcome is ambiguous.")
    if any(term in question for term in ("should", "adopt", "compare", "enterprise")):
        return RouteDecision(route=Route.DEEP_RESEARCH, reason="The decision needs multi-source evidence.")
    return RouteDecision(route=Route.QUICK_ANSWER, reason="A bounded definition is sufficient.")


def safe_parse_route(payload: object) -> RouteDecision:
    """Fail closed to clarification when an untrusted route payload is invalid."""

    try:
        return RouteDecision.model_validate(payload)
    except ValidationError:
        return RouteDecision(route=Route.CLARIFY, reason="Invalid router output; no handler was dispatched.")


def handle_route(decision: RouteDecision) -> str:
    """Map an already validated enum to an allowlisted application behavior."""

    handlers = {
        Route.QUICK_ANSWER: "Return a limited definition without claiming a cited adoption decision.",
        Route.DEEP_RESEARCH: "Start the validated research workflow.",
        Route.CLARIFY: "Ask what decision, scope, and constraints matter.",
    }
    return handlers[decision.route]
