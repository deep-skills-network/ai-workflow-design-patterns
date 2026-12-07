"""Bounded-agent tests cover tool policy, caps, and honest partial outcomes."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from common.schemas import RuntimeLimits


ROOT = Path(__file__).resolve().parents[1]


def load_demo():
    path = ROOT / "demos/06_autonomous_agent.py"
    spec = importlib.util.spec_from_file_location("autonomous_agent_demo", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "query",
    [
        "https://example.com/docs",
        "..\\private\\secret.txt",
        "docs/java/path",
        "show API key",
        "read password",
        "bad\nquery",
        "  ",
    ],
)
def test_tool_query_policy_rejects_urls_paths_credentials_and_controls(query: str) -> None:
    demo = load_demo()
    with pytest.raises(demo.ToolAuthorizationError):
        demo.validate_query(query)


def test_authorized_tools_are_read_only_fixture_functions() -> None:
    demo = load_demo()
    assert set(demo.AUTHORIZED_TOOLS) == {
        demo.ToolName.SEARCH_DOCS,
        demo.ToolName.SEARCH_GITHUB,
    }
    docs = demo.search_docs_fixture("Java instrumentation guidance")
    github = demo.search_github_fixture("OpenTelemetry Java releases")
    assert docs.source == "fixture://docs"
    assert github.source == "fixture://github"
    assert "fixture" in docs.limitation.casefold()
    assert "not real" in docs.limitation.casefold()
    assert "writes" in demo.search_github_fixture.__doc__.casefold()


def test_scripted_loop_runs_observation_decision_action_sequence() -> None:
    demo = load_demo()
    outcome = demo.run_scripted_loop(
        "success",
        demo.scripted_success_decisions(),
        RuntimeLimits(max_agent_turns=5, max_tool_calls=4),
    )
    assert outcome.status == "completed"
    assert [item.tool for item in outcome.observations] == [
        demo.ToolName.SEARCH_DOCS,
        demo.ToolName.SEARCH_GITHUB,
    ]
    assert outcome.counters.sdk_turns == 3
    assert outcome.counters.tool_calls == 2
    assert outcome.simulated is True


def test_tool_cap_returns_partial_without_executing_extra_call() -> None:
    demo = load_demo()
    decisions = (
        demo.ScriptedDecision(action="tool", tool="search_docs", query="Java guidance"),
        demo.ScriptedDecision(action="tool", tool="search_github", query="Java releases"),
        demo.ScriptedDecision(action="tool", tool="search_docs", query="More Java guidance"),
    )
    outcome = demo.run_scripted_loop(
        "tool-cap",
        decisions,
        RuntimeLimits(max_agent_turns=5, max_tool_calls=2),
    )
    assert outcome.status == "partial"
    assert outcome.reason == "simulated tool-call cap reached"
    assert len(outcome.observations) == 2
    assert outcome.counters.tool_calls == 2
    assert "Partial findings only" in outcome.final_text


def test_turn_cap_returns_partial_before_next_decision() -> None:
    demo = load_demo()
    outcome = demo.run_scripted_loop(
        "turn-cap",
        demo.scripted_success_decisions(),
        RuntimeLimits(max_agent_turns=2, max_tool_calls=4),
    )
    assert outcome.status == "partial"
    assert outcome.reason == "simulated turn cap reached"
    assert outcome.counters.sdk_turns == 2
    assert outcome.counters.tool_calls == 2


def test_scripted_decision_contract_matches_action() -> None:
    demo = load_demo()
    with pytest.raises(ValidationError):
        demo.ScriptedDecision(action="tool", query="Missing tool")
    with pytest.raises(ValidationError):
        demo.ScriptedDecision(action="final")


def test_autonomous_agent_cli_demonstrates_success_and_cap() -> None:
    completed = subprocess.run(
        [sys.executable, "demos/06_autonomous_agent.py", "--offline"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
        timeout=10,
    )
    assert completed.returncode == 0, completed.stderr
    output = completed.stdout
    assert "Scenario: scripted-adaptive-success" in output
    assert "Status: completed" in output
    assert "Scenario: scripted-tool-cap" in output
    assert "Status: partial" in output
    assert "simulated tool-call cap reached" in output
    assert "search_docs" in output
    assert "search_github" in output
    assert "restart, rollback, or changes" in output
    assert "fixed workflow" in output
