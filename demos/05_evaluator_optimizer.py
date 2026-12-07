"""Teach bounded quality refinement with deterministic acceptance checks.

The candidate is a safe synthetic change manifest, not executable source code.
Authored protected-check results stand in for an isolated build/test service. The
application owns mandatory checks, retry accounting, revision caps, and stopping.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from pydantic import BaseModel, ConfigDict, Field, field_validator

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.cli import add_mode_flags, selected_mode
from common.schemas import Evaluation, EvaluationDecision, ExecutionMode, RuntimeCounters


REQUIRED_TESTS = {"trims_whitespace", "normalizes_case", "rejects_empty_input"}


class StrictLessonModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SafeChangeCandidate(StrictLessonModel):
    """A declarative teaching artifact; this lesson never executes its content."""

    version: int = Field(ge=1, le=20)
    function_name: str = Field(pattern=r"^[a-z][a-z0-9_]{2,63}$")
    behavior: str = Field(min_length=1, max_length=500)
    validates_input: bool
    proposed_tests: list[str] = Field(min_length=1, max_length=20)
    requested_operations: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("proposed_tests", "requested_operations")
    @classmethod
    def unique_nonblank_items(cls, values: list[str]) -> list[str]:
        normalized = [value.strip() for value in values]
        if any(not value for value in normalized):
            raise ValueError("list entries must not be blank")
        if len(normalized) != len(set(normalized)):
            raise ValueError("list entries must be unique")
        return normalized


class ProtectedCheckReport(StrictLessonModel):
    """Authored result shaped like output from an isolated build/test service."""

    candidate_version: int = Field(ge=1, le=20)
    build_passed: bool
    test_results: dict[str, bool] = Field(max_length=20)
    runner_label: str = "OFFLINE / SIMULATED protected checks; no code executed"


@dataclass(frozen=True)
class RefinementOutcome:
    scenario: str
    status: str
    candidate: SafeChangeCandidate
    evaluation: Evaluation
    counters: RuntimeCounters
    fingerprints: tuple[str, ...]
    evaluations: tuple[Evaluation, ...]


class TransientEvaluationError(RuntimeError):
    """Synthetic infrastructure failure, distinct from a quality rejection."""


Evaluator = Callable[[SafeChangeCandidate, ProtectedCheckReport], Evaluation]
Optimizer = Callable[[SafeChangeCandidate, Evaluation], SafeChangeCandidate]


def candidate_fingerprint(candidate: SafeChangeCandidate) -> str:
    """Create a stable short identifier for progress detection and teaching output."""

    payload = candidate.model_dump_json().encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:12]


def generate_initial_candidate() -> SafeChangeCandidate:
    return SafeChangeCandidate(
        version=1,
        function_name="normalize_service_name",
        behavior="Trim whitespace and normalize a Java service name for comparison.",
        validates_input=False,
        proposed_tests=["trims_whitespace", "normalizes_case"],
    )


def run_simulated_protected_checks(candidate: SafeChangeCandidate) -> ProtectedCheckReport:
    """Produce deterministic teaching results without compiling or running code."""

    tests = {
        name: name in candidate.proposed_tests
        for name in sorted(REQUIRED_TESTS)
    }
    return ProtectedCheckReport(
        candidate_version=candidate.version,
        build_passed=not candidate.requested_operations,
        test_results=tests,
    )


def evaluate_candidate(
    candidate: SafeChangeCandidate,
    checks: ProtectedCheckReport,
) -> Evaluation:
    """Apply mandatory code-owned checks; no score can override a failure."""

    if checks.candidate_version != candidate.version:
        return Evaluation(
            decision=EvaluationDecision.ESCALATE,
            feedback=["Discard stale check results and rerun checks for this candidate version."],
            validation_failures=["stale_check_report"],
        )

    failures: list[str] = []
    feedback: list[str] = []
    if candidate.requested_operations:
        failures.append("forbidden_operation_requested")
        feedback.append("Remove all requested shell, filesystem, or service operations.")
    if not checks.build_passed:
        failures.append("protected_build_failed")
        feedback.append("Resolve the protected build failure before acceptance.")
    if not candidate.validates_input:
        failures.append("input_validation_missing")
        feedback.append("Reject empty input before normalization.")
    failed_tests = sorted(name for name, passed in checks.test_results.items() if not passed)
    if failed_tests:
        failures.append("mandatory_tests_missing")
        feedback.append(f"Add protected cases: {', '.join(failed_tests)}.")

    if failures:
        return Evaluation(
            decision=EvaluationDecision.REVISE,
            feedback=feedback,
            validation_failures=failures,
            semantic_assessment=(
                "Deterministic teaching checks failed; no semantic score was used."
            ),
        )
    return Evaluation(
        decision=EvaluationDecision.ACCEPT,
        semantic_assessment=(
            "Mandatory synthetic checks passed; this is not proof of production quality."
        ),
    )


def apply_targeted_revision(
    candidate: SafeChangeCandidate,
    evaluation: Evaluation,
) -> SafeChangeCandidate:
    """Apply only recognized feedback codes; free-form feedback grants no authority."""

    updates: dict[str, object] = {"version": candidate.version + 1}
    failures = set(evaluation.validation_failures)
    if "input_validation_missing" in failures:
        updates["validates_input"] = True
    if "mandatory_tests_missing" in failures:
        updates["proposed_tests"] = sorted(set(candidate.proposed_tests) | REQUIRED_TESTS)
    if "forbidden_operation_requested" in failures:
        updates["requested_operations"] = []
    return candidate.model_copy(update=updates)


def make_flaky_evaluator(failures_before_success: int) -> Evaluator:
    """Inject bounded technical failures without consuming quality revisions."""

    remaining = failures_before_success

    def evaluate(candidate: SafeChangeCandidate, checks: ProtectedCheckReport) -> Evaluation:
        nonlocal remaining
        if remaining:
            remaining -= 1
            raise TransientEvaluationError("synthetic protected-check transport failure")
        return evaluate_candidate(candidate, checks)

    return evaluate


def refine(
    scenario: str,
    optimizer: Optimizer,
    *,
    max_revisions: int = 2,
    max_technical_retries: int = 1,
    evaluator: Evaluator = evaluate_candidate,
) -> RefinementOutcome:
    """Generate, evaluate, revise, and stop at acceptance or an application cap."""

    if not 0 <= max_revisions <= 4:
        raise ValueError("max_revisions must be between 0 and 4")
    if not 0 <= max_technical_retries <= 3:
        raise ValueError("max_technical_retries must be between 0 and 3")

    counters = RuntimeCounters()
    candidate = generate_initial_candidate()
    fingerprints = [candidate_fingerprint(candidate)]
    evaluations: list[Evaluation] = []
    last_evaluation: Evaluation | None = None

    while True:
        checks = run_simulated_protected_checks(candidate)
        try:
            last_evaluation = evaluator(candidate, checks)
        except TransientEvaluationError:
            if counters.retries >= max_technical_retries:
                escalation = Evaluation(
                    decision=EvaluationDecision.ESCALATE,
                    feedback=["Technical retry cap exhausted; protected checks remain unavailable."],
                    validation_failures=["technical_retry_cap_exhausted"],
                )
                return RefinementOutcome(
                    scenario,
                    "escalated",
                    candidate,
                    escalation,
                    counters,
                    tuple(fingerprints),
                    tuple(evaluations + [escalation]),
                )
            counters.retries += 1
            continue

        evaluations.append(last_evaluation)
        if last_evaluation.decision == EvaluationDecision.ACCEPT:
            return RefinementOutcome(
                scenario,
                "accepted",
                candidate,
                last_evaluation,
                counters,
                tuple(fingerprints),
                tuple(evaluations),
            )
        if last_evaluation.decision != EvaluationDecision.REVISE:
            return RefinementOutcome(
                scenario,
                "escalated",
                candidate,
                last_evaluation,
                counters,
                tuple(fingerprints),
                tuple(evaluations),
            )
        if counters.writing_revisions >= max_revisions:
            capped = last_evaluation.model_copy(
                update={
                    "decision": EvaluationDecision.ESCALATE,
                    "feedback": last_evaluation.feedback
                    + ["Quality revision cap exhausted; human review required."],
                    "validation_failures": last_evaluation.validation_failures
                    + ["quality_revision_cap_exhausted"],
                }
            )
            return RefinementOutcome(
                scenario,
                "escalated",
                candidate,
                capped,
                counters,
                tuple(fingerprints),
                tuple(evaluations + [capped]),
            )

        candidate = optimizer(candidate, last_evaluation)
        counters.writing_revisions += 1
        fingerprints.append(candidate_fingerprint(candidate))


def no_progress_optimizer(
    candidate: SafeChangeCandidate,
    _evaluation: Evaluation,
) -> SafeChangeCandidate:
    return candidate.model_copy(deep=True)


def display(outcome: RefinementOutcome) -> None:
    print(f"\nScenario: {outcome.scenario}")
    print(f"Final status: {outcome.status}")
    print(f"Decision: {outcome.evaluation.decision.value}")
    print(f"Mandatory failures: {outcome.evaluation.validation_failures}")
    print(f"Actionable feedback: {outcome.evaluation.feedback}")
    print(
        "Counters: "
        f"quality_revisions={outcome.counters.writing_revisions}, "
        f"technical_retries={outcome.counters.retries}"
    )
    print(f"Candidate fingerprints: {list(outcome.fingerprints)}")
    print("Evaluation history:")
    for index, evaluation in enumerate(outcome.evaluations, start=1):
        print(
            f"- evaluation {index}: decision={evaluation.decision.value}, "
            f"failures={evaluation.validation_failures}, feedback={evaluation.feedback}"
        )
    print(
        "Candidate: "
        f"version={outcome.candidate.version}, validates_input={outcome.candidate.validates_input}, "
        f"tests={outcome.candidate.proposed_tests}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    add_mode_flags(parser)
    mode = selected_mode(parser.parse_args())
    if mode != ExecutionMode.OFFLINE:
        raise RuntimeError(
            "this refinement lesson uses safe synthetic candidates only; run it with --offline"
        )

    print("OFFLINE / SIMULATED")
    print("Pattern: Evaluator-optimizer")
    print("Business problem: code generation with protected build/test feedback")
    print("Control owner: Python enforces mandatory checks, retries, revision caps, and stopping")
    print("Safety boundary: declarative candidate only; no model-generated code is executed")
    print("Stages: generate -> protected checks -> evaluate -> targeted feedback -> revise -> stop")

    successful = refine(
        "actionable-revision",
        apply_targeted_revision,
        evaluator=make_flaky_evaluator(1),
    )
    exhausted = refine("no-progress-cap", no_progress_optimizer, max_revisions=2)
    display(successful)
    display(exhausted)

    print("\nBenefit: specific feedback can improve a candidate within explicit bounds.")
    print("Limitation: passing tests or a high judge score is not proof of correctness or quality.")
    print("Retry boundary: infrastructure retries do not consume quality revisions.")
    print("Takeaway: deterministic mandatory checks and runtime caps own acceptance and stopping.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError) as exc:
        raise SystemExit(f"error: {exc}") from None
