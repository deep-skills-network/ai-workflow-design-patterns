"""Evaluator-optimizer tests prove deterministic checks and bounded stopping."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from common.schemas import EvaluationDecision


ROOT = Path(__file__).resolve().parents[1]


def load_demo():
    path = ROOT / "demos/05_evaluator_optimizer.py"
    spec = importlib.util.spec_from_file_location("evaluator_optimizer_demo", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_actionable_revision_passes_mandatory_checks() -> None:
    demo = load_demo()
    outcome = demo.refine(
        "success",
        demo.apply_targeted_revision,
        evaluator=demo.make_flaky_evaluator(1),
    )
    assert outcome.status == "accepted"
    assert outcome.evaluation.decision == EvaluationDecision.ACCEPT
    assert outcome.counters.retries == 1
    assert outcome.counters.writing_revisions == 1
    assert [item.decision for item in outcome.evaluations] == [
        EvaluationDecision.REVISE,
        EvaluationDecision.ACCEPT,
    ]
    assert outcome.candidate.validates_input is True
    assert set(outcome.candidate.proposed_tests) == demo.REQUIRED_TESTS


def test_no_progress_exhausts_quality_revision_cap() -> None:
    demo = load_demo()
    outcome = demo.refine("no-progress", demo.no_progress_optimizer, max_revisions=2)
    assert outcome.status == "escalated"
    assert outcome.evaluation.decision == EvaluationDecision.ESCALATE
    assert outcome.counters.writing_revisions == 2
    assert outcome.counters.retries == 0
    assert len(set(outcome.fingerprints)) == 1
    assert "quality_revision_cap_exhausted" in outcome.evaluation.validation_failures


def test_technical_retry_cap_does_not_consume_quality_revision() -> None:
    demo = load_demo()
    outcome = demo.refine(
        "technical-failure",
        demo.apply_targeted_revision,
        max_technical_retries=1,
        evaluator=demo.make_flaky_evaluator(2),
    )
    assert outcome.status == "escalated"
    assert outcome.counters.retries == 1
    assert outcome.counters.writing_revisions == 0
    assert outcome.evaluation.validation_failures == ["technical_retry_cap_exhausted"]


def test_stale_check_report_can_never_accept() -> None:
    demo = load_demo()
    candidate = demo.generate_initial_candidate()
    checks = demo.run_simulated_protected_checks(candidate).model_copy(
        update={"candidate_version": candidate.version + 1}
    )
    evaluation = demo.evaluate_candidate(candidate, checks)
    assert evaluation.decision == EvaluationDecision.ESCALATE
    assert evaluation.validation_failures == ["stale_check_report"]


def test_forbidden_operations_fail_mandatory_checks() -> None:
    demo = load_demo()
    candidate = demo.generate_initial_candidate().model_copy(
        update={"requested_operations": ["run shell"]}
    )
    evaluation = demo.evaluate_candidate(
        candidate,
        demo.run_simulated_protected_checks(candidate),
    )
    assert evaluation.decision == EvaluationDecision.REVISE
    assert "forbidden_operation_requested" in evaluation.validation_failures
    assert "protected_build_failed" in evaluation.validation_failures


def test_candidate_contract_rejects_duplicate_tests() -> None:
    demo = load_demo()
    with pytest.raises(ValidationError, match="must be unique"):
        demo.SafeChangeCandidate(
            version=1,
            function_name="normalize_name",
            behavior="Synthetic behavior",
            validates_input=True,
            proposed_tests=["same", "same"],
        )


def test_evaluator_optimizer_cli_runs_both_paths() -> None:
    completed = subprocess.run(
        [sys.executable, "demos/05_evaluator_optimizer.py", "--offline"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
        timeout=10,
    )
    assert completed.returncode == 0, completed.stderr
    output = completed.stdout
    assert "Scenario: actionable-revision" in output
    assert "Final status: accepted" in output
    assert "decision=revise" in output
    assert "decision=accept" in output
    assert "Scenario: no-progress-cap" in output
    assert "quality_revision_cap_exhausted" in output
    assert "technical_retries=1" in output
    assert "no model-generated code is executed" in output


def test_paid_mode_is_not_silently_simulated() -> None:
    completed = subprocess.run(
        [sys.executable, "demos/05_evaluator_optimizer.py", "--openai"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
        timeout=10,
    )
    assert completed.returncode != 0
    assert "safe synthetic candidates only" in completed.stderr
