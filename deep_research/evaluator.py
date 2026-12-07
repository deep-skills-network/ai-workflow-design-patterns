"""Evaluate mandatory citation/support conditions and choose the next action.

`revise` means enough evidence exists but the draft needs correction.
`research_again` means material support is missing and only the planner may fill
the gap. Fixture support tags are authored test relationships, not a general
semantic truth checker.
"""

from __future__ import annotations

from common.schemas import Evaluation, EvaluationDecision, EvidenceRecord, ResearchBrief


def evaluate_offline(brief: ResearchBrief, evidence: list[EvidenceRecord]) -> Evaluation:
    """Return a deterministic decision; mandatory failures can never accept."""

    by_id = {item.evidence_id: item for item in evidence}
    invalid = sorted({eid for claim in brief.claims for eid in claim.evidence_ids if eid not in by_id})
    if invalid:
        return Evaluation(decision=EvaluationDecision.REVISE, feedback=[f"Remove or replace nonexistent evidence IDs: {', '.join(invalid)}"], validation_failures=["invalid_evidence_id"])
    unsupported = []
    for claim in brief.claims:
        if claim.support_tag and not any(claim.support_tag in by_id[eid].source.supports for eid in claim.evidence_ids):
            unsupported.append(claim.support_tag)
    if unsupported:
        return Evaluation(decision=EvaluationDecision.RESEARCH_AGAIN, feedback=["Do not ask the writer to invent support."], evidence_gaps=sorted(set(unsupported)), validation_failures=["claim_support_missing"])
    if not brief.claims:
        return Evaluation(decision=EvaluationDecision.ESCALATE, feedback=["No supported material claim remains."], validation_failures=["empty_brief"])
    return Evaluation(decision=EvaluationDecision.ACCEPT, semantic_assessment="Accepted against explicit fixture support relationships; not proof of real-world truth.")
