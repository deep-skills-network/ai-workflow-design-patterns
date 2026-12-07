"""Create and revise briefs from accepted evidence records only.

The offline draft intentionally contains teaching defects so the evaluator can
exercise both feedback paths. The writer may improve presentation or incorporate
new evidence; it must never manufacture a citation to fill a research gap.
"""

from __future__ import annotations

from common.schemas import Claim, EvidenceRecord, ResearchBrief


def offline_initial_draft(question: str, evidence: list[EvidenceRecord]) -> ResearchBrief:
    """Create a deterministic flawed draft used to teach validation loops."""

    first = evidence[0].evidence_id if evidence else "E999"
    return ResearchBrief(
        question=question,
        summary="A bounded evaluation should start with Java guidance and operational constraints.",
        claims=[
            Claim(text="Synthetic guidance describes a staged Java instrumentation evaluation.", evidence_ids=[first], support_tag="java_guidance"),
            Claim(text="The platform guarantees a synthetic 40% performance improvement.", evidence_ids=["E999"], support_tag="performance_claim"),
        ],
        limitations=["Offline sources are authored teaching fixtures, not real OpenTelemetry evidence."],
        interpretation="Run a scoped evaluation; this fixture does not determine adoption.",
    )


def revise_draft(draft: ResearchBrief, evidence: list[EvidenceRecord], feedback: list[str]) -> ResearchBrief:
    """Apply bounded feedback while retaining only resolvable evidence IDs."""

    valid = {item.evidence_id: item for item in evidence}
    performance = next((item for item in evidence if "performance_claim" in item.source.supports), None)
    claims = []
    for claim in draft.claims:
        if all(eid in valid for eid in claim.evidence_ids):
            claims.append(claim)
        elif claim.support_tag == "performance_claim" and valid and performance is None:
            # Correct the fabricated ID first, while deliberately retaining a valid-but-
            # irrelevant citation so the next gate demonstrates the research-again path.
            claims.append(claim.model_copy(update={"evidence_ids": [next(iter(valid))]}))
    if performance:
        claims = [claim for claim in claims if claim.support_tag != "performance_claim"]
        claims.append(Claim(text="The synthetic performance fixture says outcomes are workload-specific and require measurement.", evidence_ids=[performance.evidence_id], qualification="No universal improvement is claimed.", support_tag="performance_claim"))
    # Feedback controls the revision; it is not automatically user-facing report
    # content. Copying evaluator instructions into limitations would confuse an
    # operator and expose internal workflow mechanics as research conclusions.
    return draft.model_copy(update={"claims": claims})
