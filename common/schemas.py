"""Typed contracts shared across workflow stages.

Pydantic validates shape at module boundaries, but a valid object is not
automatically true, relevant, supported, or authorized. Domain modules perform
those additional checks. Keeping contracts here prevents prompts, fixtures,
workflow code, and tests from drifting to different field names.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ExecutionMode(StrEnum):
    OFFLINE = "offline"
    OPENAI = "openai"
    LIVE = "live"


class Route(StrEnum):
    QUICK_ANSWER = "quick_answer"
    DEEP_RESEARCH = "deep_research"
    CLARIFY = "clarify"


class WorkerType(StrEnum):
    WEB = "web"
    GITHUB = "github"
    PAPERS = "papers"


class WorkerStatus(StrEnum):
    SUCCESS = "success"
    FAILED = "failed"
    BLOCKED = "blocked"
    TIMEOUT = "timeout"


class EvaluationDecision(StrEnum):
    ACCEPT = "accept"
    REVISE = "revise"
    RESEARCH_AGAIN = "research_again"
    ESCALATE = "escalate"


class FinalStatus(StrEnum):
    ACCEPTED = "accepted"
    PARTIAL = "partial"
    CLARIFICATION = "clarification"
    QUICK_ANSWER = "quick_answer"
    FAILED = "failed"
    ESCALATED = "escalated"


class ResearchRequest(StrictModel):
    question: str = Field(min_length=3, max_length=2000)
    scope: str = Field(default="public technical evidence", max_length=500)
    source_policy: str | None = Field(default=None, max_length=500)

    @field_validator("question", "scope", "source_policy")
    @classmethod
    def remove_control_characters(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return "".join(ch for ch in value.strip() if ch >= " " or ch in "\n\t")


class RouteDecision(StrictModel):
    route: Route
    reason: str = Field(min_length=1, max_length=300)


class ResearchTask(StrictModel):
    task_id: str = Field(pattern=r"^[A-Z][A-Z0-9_-]{0,31}$")
    worker_type: WorkerType
    objective: str = Field(min_length=3, max_length=500)
    dependency_ids: list[str] = Field(default_factory=list, max_length=8)


class ResearchPlan(StrictModel):
    tasks: list[ResearchTask] = Field(min_length=1, max_length=8)


class SourceRecord(StrictModel):
    uri: str = Field(min_length=3, max_length=1000)
    title: str = Field(min_length=1, max_length=500)
    excerpt: str = Field(min_length=1, max_length=5000)
    locator: str = Field(default="document excerpt", max_length=300)
    retrieved_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    provenance: str = Field(min_length=1, max_length=500)
    source_kind: str = Field(min_length=1, max_length=50)
    metadata_only: bool = False
    version_or_date: str | None = Field(default=None, max_length=100)
    supports: list[str] = Field(default_factory=list, description="Fixture-authored support tags")


class EvidenceRecord(StrictModel):
    run_id: str
    evidence_id: str = Field(pattern=r"^E\d{3,}$")
    source: SourceRecord
    task_ids: list[str]


class WorkerResult(StrictModel):
    task_id: str
    status: WorkerStatus
    sources: list[SourceRecord] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    error_code: str | None = None


class Claim(StrictModel):
    text: str = Field(min_length=1, max_length=2000)
    evidence_ids: list[str] = Field(default_factory=list)
    qualification: str | None = None
    support_tag: str | None = None


class ResearchBrief(StrictModel):
    question: str
    summary: str
    claims: list[Claim]
    limitations: list[str]
    interpretation: str | None = None


class Evaluation(StrictModel):
    decision: EvaluationDecision
    feedback: list[str] = Field(default_factory=list)
    evidence_gaps: list[str] = Field(default_factory=list)
    validation_failures: list[str] = Field(default_factory=list)
    semantic_assessment: str = "Deterministic fixture assessment only"


class RuntimeCounters(StrictModel):
    model_requests: int = 0
    sdk_turns: int = 0
    tool_calls: int = 0
    retries: int = 0
    research_rounds: int = 0
    writing_revisions: int = 0
    input_tokens: int | None = None
    cached_input_tokens: int | None = None
    output_tokens: int | None = None


class RuntimeLimits(StrictModel):
    """Hard application limits; models cannot raise or reset these values."""

    max_concurrency: int = Field(default=3, ge=1, le=8)
    max_tasks: int = Field(default=8, ge=1, le=20)
    deadline_seconds: float = Field(default=180, gt=0, le=600)
    operation_timeout_seconds: float = Field(default=30, gt=0, le=120)
    max_retries: int = Field(default=1, ge=0, le=3)
    max_research_rounds: int = Field(default=2, ge=1, le=3)
    max_writing_revisions: int = Field(default=2, ge=0, le=4)
    max_agent_turns: int = Field(default=5, ge=1, le=10)
    max_tool_calls: int = Field(default=6, ge=1, le=20)
    max_model_requests: int = Field(default=12, ge=1, le=30)
    max_request_tokens: int = Field(default=8000, ge=256, le=100000)
    max_output_tokens: int = Field(default=1200, ge=64, le=10000)
    max_total_tokens: int | None = Field(default=30000, ge=1000)
    max_estimated_cost_usd: float | None = Field(default=0.10, gt=0)


class RunState(StrictModel):
    """Checkpointable workflow state scoped to one run ID."""

    run_id: str
    request: ResearchRequest
    plan: ResearchPlan | None = None
    task_statuses: dict[str, WorkerStatus] = Field(default_factory=dict)
    evidence_ids: list[str] = Field(default_factory=list)
    draft: ResearchBrief | None = None
    evaluation: Evaluation | None = None
    counters: RuntimeCounters = Field(default_factory=RuntimeCounters)
    current_stage: str = "created"
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    deadline_at: datetime
    final_status: FinalStatus | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

