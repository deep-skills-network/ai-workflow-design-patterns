"""Coordinate the end-to-end research state machine and bounded feedback loops.

Stage modules perform focused work; this module owns their order, counters,
checkpoints, termination, and final status. The offline workflow intentionally
exercises `revise` and `research_again` as separate paths. Production systems
would additionally need stronger durable execution and failure classification.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from common.schemas import EvaluationDecision, FinalStatus, ResearchBrief, ResearchRequest, Route, RunState, RuntimeLimits, SourceRecord, WorkerStatus
from deep_research.evaluator import evaluate_offline
from deep_research.evidence_store import EvidenceStore
from deep_research.planner import offline_plan, validate_plan
from deep_research.router import handle_route, offline_route
from deep_research.workers import fixture_worker, run_plan
from deep_research.writer import offline_initial_draft, revise_draft


class DeepResearchWorkflow:
    """Application-controlled orchestrator for one run-scoped research request."""

    def __init__(self, store: EvidenceStore, limits: RuntimeLimits | None = None, fixture_path: Path | None = None):
        self.store = store
        self.limits = limits or RuntimeLimits()
        fixture_path = fixture_path or Path("fixtures/sample_research.json")
        payload = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.sources = {task: [SourceRecord.model_validate(item) for item in items] for task, items in payload["sources"].items()}

    async def run(self, request: ResearchRequest, run_id: str, resume: bool = False, failures: set[str] | None = None) -> RunState:
        """Run or resume the offline workflow and always checkpoint a final state."""

        saved = self.store.resume(run_id)
        if resume and saved is None:
            raise ValueError(f"no checkpoint exists for run ID {run_id!r}")
        if not resume and saved is not None:
            raise ValueError(
                f"run ID {run_id!r} already exists; choose a new ID or use --resume"
            )
        if saved is not None and saved.request != request:
            raise ValueError("resume request does not match the checkpointed request")
        existing = saved if resume else None
        # A completed run is idempotent: resume returns it without repeating valid
        # model/tool work or silently resetting its counters.
        if existing and existing.final_status:
            return existing
        state = existing or RunState(run_id=run_id, request=request, deadline_at=datetime.now(timezone.utc) + timedelta(seconds=self.limits.deadline_seconds))
        try:
            if existing is None:
                state.current_stage = "routing"
                route = offline_route(request)
                state.metadata["route"] = route.route.value
                state.metadata["route_reason"] = route.reason
                if route.route == Route.CLARIFY:
                    state.final_status = FinalStatus.CLARIFICATION
                    state.draft = ResearchBrief(
                        question=request.question,
                        summary=handle_route(route),
                        claims=[],
                        limitations=["Research did not start because the request is ambiguous."],
                    )
                    state.current_stage = "complete"
                    self.store.checkpoint(state)
                    return state
                if route.route == Route.QUICK_ANSWER:
                    state.final_status = FinalStatus.QUICK_ANSWER
                    state.draft = ResearchBrief(
                        question=request.question,
                        summary=handle_route(route),
                        claims=[],
                        limitations=["This limited response is not a cited adoption brief."],
                    )
                    state.current_stage = "complete"
                    self.store.checkpoint(state)
                    return state

            state.current_stage = "planning"
            plan = offline_plan(request)
            # Validate the complete graph before dispatching the first task.
            validate_plan(plan, self.limits.max_tasks)
            state.plan = plan
            self.store.checkpoint(state)

            state.current_stage = "workers"
            worker = fixture_worker(self.sources, failures)
            results = await run_plan(
                plan,
                {"web": worker, "github": worker, "papers": worker},
                self.limits.max_concurrency,
                self.limits.operation_timeout_seconds,
                max_tasks=self.limits.max_tasks,
            )
            state.counters.research_rounds += 1
            for result in results:
                state.task_statuses[result.task_id] = result.status
                for source in result.sources:
                    record = self.store.add(run_id, source, [result.task_id])
                    if record.evidence_id not in state.evidence_ids:
                        state.evidence_ids.append(record.evidence_id)
            self.store.checkpoint(state)

            evidence = self.store.list(run_id)
            state.current_stage = "writing"
            state.draft = offline_initial_draft(request.question, evidence)
            while True:
                state.current_stage = "evaluating"
                state.evaluation = evaluate_offline(state.draft, evidence)
                self.store.checkpoint(state)
                if state.evaluation.decision == EvaluationDecision.ACCEPT:
                    incomplete = any(
                        status != WorkerStatus.SUCCESS
                        for status in state.task_statuses.values()
                    )
                    state.final_status = (
                        FinalStatus.PARTIAL if incomplete else FinalStatus.ACCEPTED
                    )
                    break
                if state.evaluation.decision == EvaluationDecision.REVISE:
                    # A presentation/citation defect consumes a writing revision,
                    # not a research round.
                    if state.counters.writing_revisions >= self.limits.max_writing_revisions:
                        state.final_status = FinalStatus.PARTIAL
                        break
                    state.counters.writing_revisions += 1
                    state.draft = revise_draft(state.draft, evidence, state.evaluation.feedback)
                    continue
                if state.evaluation.decision == EvaluationDecision.RESEARCH_AGAIN:
                    # Missing material support returns to planning. Asking the
                    # writer to "try harder" would invite invented evidence.
                    if state.counters.research_rounds >= self.limits.max_research_rounds:
                        state.final_status = FinalStatus.PARTIAL
                        break
                    gap_plan = offline_plan(request, state.evaluation.evidence_gaps)
                    validate_plan(gap_plan, self.limits.max_tasks)
                    gap_results = await run_plan(
                        gap_plan,
                        {"papers": worker},
                        self.limits.max_concurrency,
                        self.limits.operation_timeout_seconds,
                        max_tasks=self.limits.max_tasks,
                    )
                    state.counters.research_rounds += 1
                    for result in gap_results:
                        state.task_statuses[result.task_id] = result.status
                        for source in result.sources:
                            record = self.store.add(run_id, source, [result.task_id])
                            if record.evidence_id not in state.evidence_ids:
                                state.evidence_ids.append(record.evidence_id)
                    evidence = self.store.list(run_id)
                    state.draft = revise_draft(state.draft, evidence, state.evaluation.feedback)
                    continue
                state.final_status = FinalStatus.ESCALATED
                break
        except Exception as exc:
            # The teaching app preserves evidence and exposes a stable error type,
            # but does not leak raw exception text into learner-facing state.
            state.final_status = FinalStatus.PARTIAL if state.evidence_ids else FinalStatus.FAILED
            state.metadata["error_code"] = type(exc).__name__
        state.current_stage = "complete"
        self.store.checkpoint(state)
        return state
