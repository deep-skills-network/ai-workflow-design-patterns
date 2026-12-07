"""Validate paid-model configuration and construct consistently bounded agents.

This module is the only place that chooses the default model/API integration and
disables hosted tracing. It intentionally imports the SDK lazily so offline demos
do not initialize paid execution.
"""

from __future__ import annotations

import os
import warnings
from dataclasses import dataclass
from typing import Literal

from dotenv import load_dotenv

from common.schemas import ExecutionMode, RuntimeLimits


DEFAULT_MODEL = "gpt-6-luna"
DEFAULT_REASONING_EFFORT = "low"

ReasoningEffort = Literal[
    "none", "low", "medium", "high"
]

ALLOWED_REASONING_EFFORTS = {
    "none", "low", "medium", "high"
}


@dataclass(frozen=True)
class ModelConfig:
    """Shared configuration for model execution."""

    mode: ExecutionMode
    model: str
    limits: RuntimeLimits
    reasoning_effort: ReasoningEffort = "low"


def load_model_config(
    mode: ExecutionMode,
    limits: RuntimeLimits | None = None,
) -> ModelConfig:
    """Load and validate model configuration."""

    load_dotenv(override=False)

    model = (
        os.getenv("OPENAI_MODEL", DEFAULT_MODEL).strip()
        or DEFAULT_MODEL
    )

    reasoning_effort = (
        os.getenv(
            "OPENAI_REASONING_EFFORT",
            DEFAULT_REASONING_EFFORT,
        ).strip().lower()
    )

    if reasoning_effort not in ALLOWED_REASONING_EFFORTS:
        raise ValueError(
            "Invalid OPENAI_REASONING_EFFORT. "
            "Choose none, low, medium or high."
        )

    # Offline demonstrations must not require API credentials.
    if mode != ExecutionMode.OFFLINE:

        api_key = os.getenv("OPENAI_API_KEY", "").strip()

        if not api_key:
            raise RuntimeError(
                "OPENAI_API_KEY is required for "
                "--openai and --live execution."
            )

        base_url = os.getenv("OPENAI_BASE_URL", "").strip()

        if base_url and base_url.rstrip("/") != (
            "https://api.openai.com/v1"
        ):
            raise RuntimeError(
                "Only the official OpenAI API endpoint "
                "is supported by this project."
            )

        if model != DEFAULT_MODEL:
            warnings.warn(
                f"Model override: {model}. "
                f"Documented default: {DEFAULT_MODEL}. "
                "Verify model settings compatibility.",
                UserWarning,
                stacklevel=2,
            )

    return ModelConfig(
        mode=mode,
        model=model,
        limits=limits if limits is not None else RuntimeLimits(),
        reasoning_effort=reasoning_effort,
    )


def make_agent(
    name: str,
    instructions: str,
    output_type=None,
    tools=None,
    config: ModelConfig | None = None,
    model=None,
):
    """Create a consistently configured OpenAI SDK agent.

    ``model`` permits a caller-owned SDK model/client when transport lifetime or
    retry policy must be controlled explicitly. Most demos use the model name.
    """

    if config is None or config.mode == ExecutionMode.OFFLINE:
        raise RuntimeError(
            "SDK Agent construction requires "
            "an explicit paid execution mode."
        )

    # Lazy imports keep the offline path independent
    # of this SDK initialization.
    from agents import (
        Agent,
        ModelSettings,
        set_default_openai_api,
        set_tracing_disabled,
    )
    from openai.types.shared import Reasoning

    # Application-wide SDK configuration.
    set_default_openai_api("responses")
    set_tracing_disabled(True)

    return Agent(
        name=name,
        model=model if model is not None else config.model,
        instructions=instructions,
        output_type=output_type,
        tools=list(tools) if tools is not None else [],
        model_settings=ModelSettings(
            max_tokens=config.limits.max_output_tokens,
            reasoning=Reasoning(
                effort=config.reasoning_effort
            ),
            parallel_tool_calls=False,
        ),
    )
