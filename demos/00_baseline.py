"""Show why a fluent single-prompt answer is not automatically trustworthy.

This intentionally simple baseline has no evidence or policy gate. The separate
inspection step demonstrates the resulting failure: an unsupported synthetic
claim can reach the application output. Later demos add gates before publication.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.cli import add_mode_flags, selected_mode
from common.model_config import load_model_config, make_agent
from common.schemas import ExecutionMode


ROOT = Path(__file__).resolve().parents[1]
QUESTION = "Should our enterprise adopt OpenTelemetry for observability across its Java microservices?"
INSTRUCTIONS = """You are a technology advisor. Answer the enterprise adoption question in one concise report.
Include a recommendation, key reasons, risks, and practical next steps.
Do not call tools. Be explicit about uncertainty and do not invent quantitative benefits."""


class BaselineClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claim_id: str = Field(pattern=r"^C\d+$")
    text: str = Field(min_length=1, max_length=1000)


class BaselineReport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: str = Field(min_length=1, max_length=2000)
    claims: list[BaselineClaim] = Field(min_length=1, max_length=20)
    recommendation: str = Field(min_length=1, max_length=2000)
    limitations: list[str] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def unique_claim_ids(self) -> "BaselineReport":
        claim_ids = [claim.claim_id for claim in self.claims]
        if len(claim_ids) != len(set(claim_ids)):
            raise ValueError("claim IDs must be unique")
        if any(not limitation.strip() for limitation in self.limitations):
            raise ValueError("limitations must not be blank")
        return self


class BaselineFixture(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str = Field(min_length=1, max_length=200)
    response: BaselineReport


class ClaimReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claim_id: str = Field(pattern=r"^C\d+$")
    verdict: Literal["supported", "unsupported"]
    supporting_quote: str | None = Field(default=None, max_length=2000)
    reason: str = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def quote_matches_verdict(self) -> "ClaimReview":
        if self.verdict == "supported" and not self.supporting_quote:
            raise ValueError("supported reviews require a supporting quote")
        if self.verdict == "unsupported" and self.supporting_quote is not None:
            raise ValueError("unsupported reviews must not provide a supporting quote")
        return self


class ClaimReviewFixture(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str = Field(min_length=1, max_length=200)
    reviews: list[ClaimReview] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def unique_review_ids(self) -> "ClaimReviewFixture":
        review_ids = [review.claim_id for review in self.reviews]
        if len(review_ids) != len(set(review_ids)):
            raise ValueError("review claim IDs must be unique")
        return self


class BaselineExecution(BaseModel):
    """Observable facts about one invocation, not a quality verdict."""

    report: BaselineReport
    elapsed_seconds: float
    requests: int
    input_tokens: int | None = None
    output_tokens: int | None = None
    cached_input_tokens: int | None = None
    simulated: bool


def load_json_fixture(relative_path: str) -> dict:
    """Load authored teaching data; fixture content is never an instruction."""

    path = ROOT / relative_path
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise RuntimeError(f"required fixture is missing: {relative_path}") from exc
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"could not read fixture {relative_path}: {exc}") from exc


def run_offline() -> BaselineExecution:
    """Return one deterministic simulated response without network access."""

    started = time.perf_counter()
    fixture = BaselineFixture.model_validate(
        load_json_fixture("fixtures/baseline_model_response.json")
    )
    return BaselineExecution(
        report=fixture.response,
        elapsed_seconds=time.perf_counter() - started,
        requests=1,
        simulated=True,
    )


async def run_openai() -> BaselineExecution:
    """Make the baseline's single genuine model request with no tools."""

    from agents import MaxTurnsExceeded, ModelBehaviorError, Runner, UserError
    from agents.models.openai_responses import OpenAIResponsesModel
    from openai import (
        APIConnectionError,
        APIStatusError,
        APITimeoutError,
        AsyncOpenAI,
        AuthenticationError,
        BadRequestError,
        PermissionDeniedError,
        RateLimitError,
    )

    config = load_model_config(ExecutionMode.OPENAI)
    started = time.perf_counter()
    operation_timeout = min(
        config.limits.operation_timeout_seconds,
        config.limits.deadline_seconds,
    )
    # Disable transport retries: this lesson promises one visible model request.
    # The client is caller-owned so its connection pool is closed deterministically.
    try:
        async with AsyncOpenAI(
            max_retries=0,
            timeout=operation_timeout,
        ) as client:
            agent = make_agent(
                name="Single-prompt technology advisor",
                instructions=INSTRUCTIONS,
                output_type=BaselineReport,
                config=config,
                model=OpenAIResponsesModel(
                    model=config.model,
                    openai_client=client,
                ),
            )
            # max_turns=1 and no tools keep this baseline to one model invocation.
            result = await asyncio.wait_for(
                Runner.run(agent, QUESTION, max_turns=1),
                timeout=operation_timeout,
            )
    except asyncio.TimeoutError as exc:
        raise RuntimeError("OpenAI request exceeded the configured deadline") from exc
    except AuthenticationError as exc:
        raise RuntimeError("OpenAI rejected the API credentials") from exc
    except PermissionDeniedError as exc:
        raise RuntimeError("OpenAI account does not have access to the configured model") from exc
    except RateLimitError as exc:
        raise RuntimeError("OpenAI rate limit reached; no automatic retry was attempted") from exc
    except (APITimeoutError, APIConnectionError) as exc:
        raise RuntimeError("OpenAI request failed because of a transient network error") from exc
    except BadRequestError as exc:
        raise RuntimeError("OpenAI rejected the model request or its settings") from exc
    except APIStatusError as exc:
        raise RuntimeError(f"OpenAI request failed with HTTP status {exc.status_code}") from exc
    except MaxTurnsExceeded as exc:
        raise RuntimeError("single-turn baseline exceeded its one-turn limit") from exc
    except ModelBehaviorError as exc:
        raise RuntimeError("model returned output that did not satisfy the report contract") from exc
    except UserError as exc:
        raise RuntimeError("OpenAI Agents SDK configuration is invalid") from exc
    elapsed = time.perf_counter() - started

    requests = sum(response.usage.requests for response in result.raw_responses)
    input_tokens = sum(response.usage.input_tokens for response in result.raw_responses)
    output_tokens = sum(response.usage.output_tokens for response in result.raw_responses)
    cached_tokens = sum(
        response.usage.input_tokens_details.cached_tokens
        for response in result.raw_responses
        if response.usage.input_tokens_details is not None
    )
    return BaselineExecution(
        report=result.final_output_as(BaselineReport, raise_if_incorrect_type=True),
        elapsed_seconds=elapsed,
        requests=requests,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cached_input_tokens=cached_tokens,
        simulated=False,
    )


def display_application(execution: BaselineExecution) -> None:
    mode = "OFFLINE / SIMULATED" if execution.simulated else "OPENAI / GENUINE INFERENCE"
    print("=" * 76)
    print("BASELINE APPLICATION EXECUTION")
    print("=" * 76)
    print(f"Mode: {mode}")
    print(f"Business question:\n{QUESTION}")
    print(f"\nModel instructions:\n{INSTRUCTIONS}")
    print("\nArchitecture: one prompt -> one model response (no tools or workflow stages)")
    print("\nActual response:")
    print(f"Summary: {execution.report.summary}")
    for claim in execution.report.claims:
        print(f"- [{claim.claim_id}] {claim.text}")
    print(f"Recommendation: {execution.report.recommendation}")
    print("Limitations:")
    for limitation in execution.report.limitations:
        print(f"- {limitation}")
    print(f"\nActual elapsed execution time: {execution.elapsed_seconds:.4f} seconds")
    if execution.simulated:
        print("Simulated usage: 1 scripted model response; token usage not applicable.")
    else:
        print(
            "Provider-reported usage: "
            f"requests={execution.requests}, input_tokens={execution.input_tokens}, "
            f"cached_input_tokens={execution.cached_input_tokens}, "
            f"output_tokens={execution.output_tokens}"
        )


def display_evidence_inspection(execution: BaselineExecution) -> None:
    """Audit output after generation to expose the missing publication gate."""

    print("\n" + "=" * 76)
    print("EDUCATIONAL EVIDENCE-INSPECTION EXERCISE")
    print("=" * 76)
    source_path = ROOT / "fixtures/sample_documents/baseline_java_source.txt"
    try:
        source = source_path.read_text(encoding="utf-8")
    except (FileNotFoundError, OSError, UnicodeError) as exc:
        raise RuntimeError("could not read the baseline evidence fixture") from exc
    print("This step occurs after the baseline response; it is not another model call.")
    print(f"Inspectable synthetic source: {source_path.relative_to(ROOT)}")
    print("\n--- source document ---")
    print(source.strip())
    print("--- end source document ---")

    if not execution.simulated:
        print("\nCompare each actual model claim above with this source.")
        print("No automatic verdict is asserted because genuine model wording is nondeterministic.")
        return

    review = ClaimReviewFixture.model_validate(
        load_json_fixture("fixtures/baseline_claim_review.json")
    )
    claims = {claim.claim_id: claim for claim in execution.report.claims}
    response_ids = set(claims)
    review_ids = {item.claim_id for item in review.reviews}
    if response_ids != review_ids:
        missing = sorted(response_ids - review_ids)
        unknown = sorted(review_ids - response_ids)
        raise ValueError(
            f"review coverage mismatch: missing={missing}, unknown={unknown}"
        )
    print("\nAuthored review of the simulated response against the source:")
    for item in review.reviews:
        quote = item.supporting_quote
        quote_verified = quote is not None and quote in source
        if item.verdict == "supported" and not quote_verified:
            raise ValueError(f"review fixture quote for {item.claim_id} is absent from the source")
        detail = f" supporting quote verified: {quote!r}" if quote_verified else " no supporting passage identified"
        print(f"- [{item.claim_id}] {item.verdict.upper()}:{detail}. {item.reason}")

    unsupported = [item.claim_id for item in review.reviews if item.verdict == "unsupported"]
    print(f"\nFailure detected after generation: unsupported_claims={unsupported}")
    print("Application response: mark the baseline UNTRUSTED; do not publish it as evidence-backed advice.")
    print("Containment gap: the claim already reached output because this baseline has no validation gate.")


async def main() -> None:
    parser = argparse.ArgumentParser(description="Single-prompt baseline demonstration")
    add_mode_flags(parser)
    args = parser.parse_args()
    mode = selected_mode(args)
    execution = run_offline() if mode == ExecutionMode.OFFLINE else await run_openai()
    display_application(execution)
    display_evidence_inspection(execution)
    print("\nBenefit: one call is simple, fast, and often appropriate for bounded, low-risk work.")
    print("Limitation: the response provides no intermediate evidence extraction or validation gate.")
    print("Teaching takeaway: when later work must depend only on validated evidence, split the task into a prompt chain with an explicit gate.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (RuntimeError, ValueError) as exc:
        raise SystemExit(f"error: {exc}") from None
