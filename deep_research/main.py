"""Command-line application boundary for the Deep Research Assistant.

This module parses user intent, selects an explicit execution mode, configures
local diagnostics and storage, invokes the workflow, and renders its result. It
does not contain research policy. Paid execution is deliberately not started
without an explicitly authorized smoke-test budget.
"""

from __future__ import annotations

import argparse, asyncio, os, uuid
from pathlib import Path

from common.cli import add_mode_flags, selected_mode
from common.logging_config import configure_logging
from common.model_config import load_model_config
from common.schemas import ExecutionMode, ResearchRequest
from deep_research.evidence_store import EvidenceStore
from deep_research.workflow import DeepResearchWorkflow

DEFAULT_QUESTION="Should our enterprise adopt OpenTelemetry for observability across its Java microservices?"

async def run(args):
    """Configure one CLI run and render report output separately from logs."""

    mode=selected_mode(args)
    if mode != ExecutionMode.OFFLINE:
        load_model_config(mode)
        raise RuntimeError("Paid/live workflow preflight passed, but execution was not started: provide explicit owner-authorized smoke budget. Offline remains the classroom default.")
    run_id=args.run_id or uuid.uuid4().hex[:12]
    data_dir=Path(os.getenv("APP_DATA_DIR",".local/data")); db_path=Path(args.db) if args.db else data_dir/"research.sqlite3"; log_path=Path(args.log) if args.log else Path(".local/logs")/f"{run_id}.log"
    logger=configure_logging(log_path,os.getenv("LOG_LEVEL","INFO")); logger.info("run_id=%s stage=start mode=offline scenario=%s",run_id,args.scenario)
    store=EvidenceStore(db_path)
    try:
        workflow=DeepResearchWorkflow(store); failures={"GITHUB"} if args.scenario=="partial-failure" else None
        state=await workflow.run(ResearchRequest(question=args.question),run_id,resume=args.resume,failures=failures)
        print("OFFLINE / SIMULATED - synthetic evidence, not real OpenTelemetry research")
        print(f"Run ID: {run_id}\nStatus: {state.final_status.value if state.final_status else 'unknown'}\nStages: route -> plan -> workers -> evidence store -> writer -> evaluator")
        if state.draft:
            print(f"\nSummary: {state.draft.summary}")
            for claim in state.draft.claims: print(f"- {claim.text} {claim.evidence_ids}")
            print("Limitations:",*state.draft.limitations,sep="\n- ")
        print(f"\nFeedback paths exercised: revise={state.counters.writing_revisions}, research rounds={state.counters.research_rounds}")
        print("References:",*store.render_references(run_id,state.evidence_ids),sep="\n")
        print(f"Diagnostics: {log_path}")
        logger.info("run_id=%s stage=complete status=%s evidence_ids=%s revisions=%s rounds=%s",run_id,state.final_status,state.evidence_ids,state.counters.writing_revisions,state.counters.research_rounds)
    finally: store.close()

def main():
    """Define stable CLI flags and convert expected setup errors to exit code 2."""

    parser=argparse.ArgumentParser(description="Bounded Deep Research Assistant"); add_mode_flags(parser,live=True)
    parser.add_argument("--question",default=DEFAULT_QUESTION); parser.add_argument("--scenario",choices=["default","partial-failure"],default="default")
    parser.add_argument("--run-id"); parser.add_argument("--resume",action="store_true"); parser.add_argument("--db"); parser.add_argument("--log")
    args=parser.parse_args()
    try: asyncio.run(run(args))
    except (RuntimeError,ValueError) as exc: parser.exit(2,f"error: {exc}\n")
if __name__=="__main__": main()
