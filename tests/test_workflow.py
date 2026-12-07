"""Workflow tests: feedback loops, caps, partial results, and resume stay bounded."""

from datetime import datetime,timezone,timedelta
from pathlib import Path
import pytest
from common.schemas import ResearchRequest,RuntimeLimits,FinalStatus,RunState
from deep_research.evidence_store import EvidenceStore
from deep_research.workflow import DeepResearchWorkflow

async def test_default_exercises_both_loops_and_accepts(tmp_path:Path):
    store=EvidenceStore(tmp_path/"x.db")
    try:
        state=await DeepResearchWorkflow(store).run(ResearchRequest(question="Should our enterprise adopt OpenTelemetry for Java?"),"run1")
        assert state.final_status==FinalStatus.ACCEPTED; assert state.counters.writing_revisions==1; assert state.counters.research_rounds==2; assert "E999" not in [x for c in state.draft.claims for x in c.evidence_ids]
    finally: store.close()

async def test_research_cap_returns_honest_partial(tmp_path:Path):
    store=EvidenceStore(tmp_path/"x.db")
    try:
        state=await DeepResearchWorkflow(store,RuntimeLimits(max_research_rounds=1)).run(ResearchRequest(question="Should our enterprise adopt OpenTelemetry for Java?"),"run2")
        assert state.final_status==FinalStatus.PARTIAL
    finally: store.close()

async def test_worker_failure_cannot_finish_as_accepted(tmp_path:Path):
    store=EvidenceStore(tmp_path/"x.db")
    try:
        state=await DeepResearchWorkflow(store).run(
            ResearchRequest(question="Should our enterprise adopt OpenTelemetry for Java?"),
            "partial-worker",
            failures={"GITHUB"},
        )
        assert state.final_status==FinalStatus.PARTIAL
        assert state.task_statuses["GITHUB"].value=="failed"
    finally: store.close()

async def test_quick_and_clarify_routes_skip_research(tmp_path:Path):
    store=EvidenceStore(tmp_path/"x.db")
    try:
        workflow=DeepResearchWorkflow(store)
        quick=await workflow.run(ResearchRequest(question="What is OpenTelemetry?"),"quick")
        clarify=await workflow.run(ResearchRequest(question="research"),"clarify")
        assert quick.final_status==FinalStatus.QUICK_ANSWER
        assert clarify.final_status==FinalStatus.CLARIFICATION
        assert quick.plan is None and clarify.plan is None
        assert quick.evidence_ids==[] and clarify.evidence_ids==[]
    finally: store.close()

async def test_checkpoint_resume_does_not_repeat_complete_run(tmp_path:Path):
    store=EvidenceStore(tmp_path/"x.db")
    try:
        workflow=DeepResearchWorkflow(store); first=await workflow.run(ResearchRequest(question="Should our enterprise adopt OpenTelemetry for Java?"),"run3"); resumed=await workflow.run(first.request,"run3",resume=True)
        assert resumed==first
    finally: store.close()

async def test_resume_requires_existing_compatible_checkpoint(tmp_path:Path):
    store=EvidenceStore(tmp_path/"x.db")
    try:
        workflow=DeepResearchWorkflow(store)
        request=ResearchRequest(question="Should our enterprise adopt OpenTelemetry for Java?")
        with pytest.raises(ValueError,match="no checkpoint exists"):
            await workflow.run(request,"missing",resume=True)
        await workflow.run(request,"existing")
        with pytest.raises(ValueError,match="already exists"):
            await workflow.run(request,"existing")
        with pytest.raises(ValueError,match="does not match"):
            await workflow.run(ResearchRequest(question="Compare two observability platforms"),"existing",resume=True)
    finally: store.close()
