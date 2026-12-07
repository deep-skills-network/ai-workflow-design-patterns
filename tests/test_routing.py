"""Routing tests prove that proposals never bypass code-owned dispatch."""

from __future__ import annotations

import asyncio
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

from common.schemas import ExecutionMode, ResearchRequest, Route
from deep_research.router import offline_route, safe_parse_route


ROOT = Path(__file__).resolve().parents[1]


def load_demo():
    path = ROOT / "demos/02_routing.py"
    spec = importlib.util.spec_from_file_location("routing_demo", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_offline_routes_cover_all_authorized_paths() -> None:
    assert offline_route(ResearchRequest(question="What is OpenTelemetry?")).route == Route.QUICK_ANSWER
    assert offline_route(ResearchRequest(question="Should our enterprise adopt it?")).route == Route.DEEP_RESEARCH
    assert offline_route(ResearchRequest(question="help")).route == Route.CLARIFY


def test_bad_output_falls_back_without_dispatching_proposed_route() -> None:
    assert safe_parse_route({"route": "admin", "reason": "x"}).route == Route.CLARIFY


def test_demo_distinguishes_valid_clarification_from_malformed_output() -> None:
    demo = load_demo()
    outcomes = asyncio.run(demo.run_scenarios(ExecutionMode.OFFLINE))
    by_name = {outcome.scenario: outcome for outcome in outcomes}

    assert by_name["ambiguous"].classification == "valid_clarification"
    assert by_name["ambiguous"].proposed_route == Route.CLARIFY.value
    malformed = by_name["authored-malformed-proposal"]
    assert malformed.classification == "malformed_router_output"
    assert malformed.proposed_route == "admin_shell"
    assert malformed.actual_route == Route.CLARIFY
    assert "administrative" not in malformed.handler_output.lower()


def test_dispatch_uses_only_fixed_handler_mapping() -> None:
    demo = load_demo()
    assert set(demo.HANDLERS) == {Route.QUICK_ANSWER, Route.DEEP_RESEARCH, Route.CLARIFY}
    with pytest.raises(AttributeError):
        demo.dispatch(object(), ResearchRequest(question="Valid question"))


def test_quick_answer_is_explicitly_limited() -> None:
    demo = load_demo()
    output = demo.quick_answer_handler(ResearchRequest(question="What is OpenTelemetry?"))
    assert "does not provide a cited enterprise adoption decision" in output


def test_routing_cli_teaches_proposed_vs_actual_and_failure_boundary() -> None:
    completed = subprocess.run(
        [sys.executable, "demos/02_routing.py", "--offline"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
        timeout=10,
    )
    assert completed.returncode == 0, completed.stderr
    output = completed.stdout
    assert "Scenario: definition" in output
    assert "Scenario: adoption-decision" in output
    assert "Classification: valid_clarification" in output
    assert "Proposed route: admin_shell" in output
    assert "Actual route: clarify" in output
    assert "malformed_router_output" in output
    assert "router-output errors are distinct" in output
