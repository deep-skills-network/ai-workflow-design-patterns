"""Validate model configuration and construct consistently bounded agents.

This module is the only place that chooses the model provider, the API integration
and the default model, and that disables hosted tracing. It imports the SDK lazily
so offline demos do not initialize model execution.

Providers (selected with the ``MODEL_PROVIDER`` environment variable):

- ``openai`` (default when unset): paid inference against the official OpenAI
  endpoint through the Responses API. Requires ``OPENAI_API_KEY``.
- ``ollama``: free local inference against an Ollama server (tested with Ollama
  0.31.2) through its OpenAI-compatible Chat Completions endpoint.
  - Why Chat Completions and not Responses: Ollama's Chat Completions support is
    the mature path for JSON-schema structured output and tool calling, both of
    which the demos depend on.
  - No API key is needed; the OpenAI client still requires a non-empty value, so a
    placeholder (``ollama``) is sent and ignored by the server.
  - ``reasoning`` settings are not sent: models such as ``llama3.1:8b`` do not
    accept a reasoning effort, and Ollama could reject the request.

Configuration (environment variables, ``.env`` never overrides real env vars):

- ``MODEL_PROVIDER``: ``openai`` or ``ollama``.
- ``OPENAI_API_KEY`` / ``OPENAI_MODEL`` / ``OPENAI_REASONING_EFFORT`` /
  ``OPENAI_BASE_URL``: used only by the ``openai`` provider.
- ``OLLAMA_BASE_URL``: default ``http://localhost:11434/v1``.
- ``OLLAMA_MODEL``: default ``llama3.1:8b``; must be pulled (``ollama pull``) and
  support tool calling for demo 06.
- ``OLLAMA_OPERATION_TIMEOUT_SECONDS``: default 120. Local models are slower than
  the hosted API, and the first request also loads the model into memory, so the
  30-second hosted default would time out.

Callers keep using the ``--openai`` CLI flag to mean "real model inference"; the
provider behind it comes from ``MODEL_PROVIDER``.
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

OPENAI_OFFICIAL_BASE_URL = "https://api.openai.com/v1"
DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434/v1"
DEFAULT_OLLAMA_MODEL = "llama3.1:8b"
DEFAULT_OLLAMA_OPERATION_TIMEOUT_SECONDS = 120.0

# Ollama ignores the key, but the OpenAI client refuses an empty one.
OLLAMA_PLACEHOLDER_API_KEY = "ollama"

ModelProvider = Literal["openai", "ollama"]
ALLOWED_PROVIDERS = {"openai", "ollama"}

ReasoningEffort = Literal[
    "none", "low", "medium", "high"
]

ALLOWED_REASONING_EFFORTS = {
    "none", "low", "medium", "high"
}


@dataclass(frozen=True)
class ModelConfig:
    """Shared configuration for model execution.

    - ``provider``: which backend serves inference (``openai`` or ``ollama``).
    - ``model``: model name sent to that backend.
    - ``base_url``: endpoint for the provider; ``None`` means the SDK default
      (official OpenAI endpoint).
    - ``limits``: hard application limits, owned by Python, not the model.
    - ``reasoning_effort``: sent only to the ``openai`` provider.
    """

    mode: ExecutionMode
    model: str
    limits: RuntimeLimits
    reasoning_effort: ReasoningEffort = "low"
    provider: ModelProvider = "openai"
    base_url: str | None = None

    @property
    def provider_label(self) -> str:
        """Human-readable provider name for error messages, e.g. ``Ollama``."""

        return "Ollama" if self.provider == "ollama" else "OpenAI"


def selected_provider() -> ModelProvider:
    """Return the configured provider after loading ``.env``.

    - Raises ``ValueError`` for an unknown ``MODEL_PROVIDER`` so a typo never
      silently falls back to paid inference.
    """

    load_dotenv(override=False)
    provider = os.getenv("MODEL_PROVIDER", "openai").strip().lower() or "openai"
    if provider not in ALLOWED_PROVIDERS:
        raise ValueError("Invalid MODEL_PROVIDER. Choose openai or ollama.")
    return provider  # type: ignore[return-value]


def load_model_config(
    mode: ExecutionMode,
    limits: RuntimeLimits | None = None,
) -> ModelConfig:
    """Load and validate model configuration for the selected provider.

    - Inputs: execution ``mode`` and optional caller-owned ``limits``.
    - Output: an immutable ``ModelConfig``.
    - Raises ``ValueError`` for invalid provider/effort/timeout values and
      ``RuntimeError`` when the ``openai`` provider lacks a key or points at a
      non-official endpoint.
    - Offline mode never requires credentials or a running server.
    """

    provider = selected_provider()

    if provider == "ollama":
        return _load_ollama_config(mode, limits)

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

        if base_url and base_url.rstrip("/") != OPENAI_OFFICIAL_BASE_URL:
            raise RuntimeError(
                "Only the official OpenAI API endpoint "
                "is supported by the openai provider. "
                "Set MODEL_PROVIDER=ollama for a local server."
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
        provider="openai",
        base_url=None,
    )


def _load_ollama_config(
    mode: ExecutionMode,
    limits: RuntimeLimits | None,
) -> ModelConfig:
    """Build the ``ollama`` provider configuration.

    - Business rule: when the caller supplies no ``limits``, the per-operation
      timeout is raised to ``OLLAMA_OPERATION_TIMEOUT_SECONDS`` (default 120 s,
      the ``RuntimeLimits`` maximum) because local inference and first-time model
      loading are slower than the hosted API. Explicit caller limits are kept.
    - No API key or endpoint allow-list check: the server is local and free.
    """

    model = os.getenv("OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL).strip() or DEFAULT_OLLAMA_MODEL
    base_url = (
        os.getenv("OLLAMA_BASE_URL", DEFAULT_OLLAMA_BASE_URL).strip()
        or DEFAULT_OLLAMA_BASE_URL
    ).rstrip("/")

    if limits is None:
        raw_timeout = os.getenv(
            "OLLAMA_OPERATION_TIMEOUT_SECONDS",
            str(DEFAULT_OLLAMA_OPERATION_TIMEOUT_SECONDS),
        ).strip() or str(DEFAULT_OLLAMA_OPERATION_TIMEOUT_SECONDS)  # blank -> default
        try:
            timeout = float(raw_timeout)
        except ValueError as exc:
            raise ValueError("OLLAMA_OPERATION_TIMEOUT_SECONDS must be a number.") from exc
        # RuntimeLimits validates the range (0 < timeout <= 120).
        limits = RuntimeLimits(operation_timeout_seconds=timeout)

    return ModelConfig(
        mode=mode,
        model=model,
        limits=limits,
        reasoning_effort="none",
        provider="ollama",
        base_url=base_url,
    )


def make_model_client(config: ModelConfig, timeout: float):
    """Create a caller-owned async OpenAI-compatible client for the provider.

    - Inputs: ``config`` (provider, endpoint) and per-request ``timeout`` seconds.
    - Output: ``openai.AsyncOpenAI``; the caller must close it (``await
      client.close()`` or ``async with``) so connection pools are released.
    - ``max_retries=0``: the demos promise a visible, bounded number of requests,
      so transport-level retries are disabled for every provider.
    """

    from openai import AsyncOpenAI

    if config.provider == "ollama":
        return AsyncOpenAI(
            base_url=config.base_url,
            api_key=OLLAMA_PLACEHOLDER_API_KEY,
            max_retries=0,
            timeout=timeout,
        )
    return AsyncOpenAI(max_retries=0, timeout=timeout)


def make_sdk_model(config: ModelConfig, client):
    """Wrap ``client`` in the Agents SDK model class that suits the provider.

    - ``openai``: ``OpenAIResponsesModel`` (Responses API, the project default).
    - ``ollama``: ``OpenAIChatCompletionsModel`` (see module docs for why).
    - Output is passed as ``model=`` to ``make_agent``.
    """

    if config.provider == "ollama":
        from agents.models.openai_chatcompletions import OpenAIChatCompletionsModel

        return OpenAIChatCompletionsModel(model=config.model, openai_client=client)

    from agents.models.openai_responses import OpenAIResponsesModel

    return OpenAIResponsesModel(model=config.model, openai_client=client)


# JSON-schema keywords dropped for Ollama (verified against Ollama 0.31.2 with
# llama3.1:8b). Large minLength/maxLength bounds make grammar compilation fail with
# "failed to parse grammar" (HTTP 400); ``format`` is not supported by the
# converter. minItems/maxItems compile fine and are kept.
RELAXED_SCHEMA_KEYWORDS = frozenset({"minLength", "maxLength", "format"})

# Regex shorthand classes Ollama's grammar cannot parse, with equivalent classes.
# Example: ``^C\d+$`` fails, ``^C[0-9]+$`` works and is enforced during generation.
PATTERN_SHORTHAND_REPLACEMENTS = {
    r"\d": "[0-9]",
    r"\w": "[A-Za-z0-9_]",
}


def translate_pattern_for_ollama(pattern: str) -> str | None:
    """Rewrite a regex so Ollama's grammar converter accepts it.

    - Returns the rewritten pattern, or ``None`` when it cannot be made safe; the
      caller then drops it (Python validation still enforces it).
    - Rules (observed on Ollama 0.31.2): the pattern must be anchored with ``^``
      and ``$``, and must not use shorthand classes such as ``\\d``.
    - Shorthands inside a bracket class (e.g. ``[\\d_]``) would nest brackets, so
      any pattern with a remaining backslash is treated as unsafe.
    """

    if not (pattern.startswith("^") and pattern.endswith("$")):
        return None
    rewritten = pattern
    for shorthand, replacement in PATTERN_SHORTHAND_REPLACEMENTS.items():
        rewritten = rewritten.replace(shorthand, replacement)
    if "\\" in rewritten or "[[" in rewritten:
        return None
    return rewritten


def relax_json_schema(schema):
    """Return a copy of ``schema`` that Ollama's grammar converter can compile.

    - Drops ``RELAXED_SCHEMA_KEYWORDS``; rewrites ``pattern`` with
      ``translate_pattern_for_ollama`` and drops it only when it cannot be made safe.

    - Input: a JSON-schema dict/list (as produced by Pydantic / the Agents SDK).
    - Output: a new structure; the input is not mutated.
    - Only *generation* is relaxed. Property names, types, ``required`` and
      ``enum`` are kept so the model still emits the right shape.
    - Each dropped keyword is restated in the node's ``description`` (e.g.
      ``Constraints: pattern=^C\\d+$, maxLength=1000``) so the model still sees
      the rule as guidance even though the grammar no longer enforces it.
    - Keys named like a keyword inside ``properties`` (e.g. a field called
      ``pattern``) are field names, not keywords, and are kept.
    """

    if isinstance(schema, list):
        return [relax_json_schema(item) for item in schema]
    if not isinstance(schema, dict):
        return schema
    relaxed = {}
    dropped = []
    for key, value in schema.items():
        if key in ("properties", "$defs", "definitions") and isinstance(value, dict):
            relaxed[key] = {name: relax_json_schema(sub) for name, sub in value.items()}
        elif key == "pattern" and isinstance(value, str):
            translated = translate_pattern_for_ollama(value)
            if translated is None:
                dropped.append(f"{key}={value}")
            else:
                relaxed[key] = translated
        elif key in RELAXED_SCHEMA_KEYWORDS:
            dropped.append(f"{key}={value}")
        else:
            relaxed[key] = relax_json_schema(value)
    if dropped:
        # Keep the rule visible to the model as text, so it can still comply.
        hint = "Constraints: " + ", ".join(dropped)
        existing = relaxed.get("description")
        relaxed["description"] = f"{existing}. {hint}" if existing else hint
    return relaxed


def make_relaxed_output_schema(output_type):
    """Wrap ``output_type`` so Ollama receives a grammar-safe schema.

    - Output: an ``agents.AgentOutputSchemaBase`` whose ``json_schema()`` is
      relaxed (see ``relax_json_schema``) and whose ``validate_json`` delegates to
      the SDK's normal strict Pydantic validation.
    - Why this is safe: Python still enforces every dropped constraint after the
      model replies. A reply that breaks one raises ``ModelBehaviorError``, which
      the demos already handle as a contract violation. The course principle
      (Python validates, the model proposes) is unchanged.
    """

    from agents import AgentOutputSchema, AgentOutputSchemaBase

    strict = AgentOutputSchema(output_type)

    class RelaxedOutputSchema(AgentOutputSchemaBase):
        """Grammar-safe schema for generation, strict schema for validation."""

        def is_plain_text(self) -> bool:
            return strict.is_plain_text()

        def name(self) -> str:
            return strict.name()

        def json_schema(self):
            return relax_json_schema(strict.json_schema())

        def is_strict_json_schema(self) -> bool:
            return strict.is_strict_json_schema()

        def validate_json(self, json_str: str):
            return strict.validate_json(json_str)

    return RelaxedOutputSchema()


def make_agent(
    name: str,
    instructions: str,
    output_type=None,
    tools=None,
    config: ModelConfig | None = None,
    model=None,
):
    """Create a consistently configured OpenAI Agents SDK agent.

    ``model`` permits a caller-owned SDK model/client when transport lifetime or
    retry policy must be controlled explicitly. Most demos use the model name.

    - For the ``ollama`` provider with no ``model``, a Chat Completions model with
      its own client is created, because a bare model name would be sent to the
      SDK's default (official OpenAI) client.
    - For the ``ollama`` provider, ``output_type`` is wrapped by
      ``make_relaxed_output_schema`` so generation uses a grammar-safe schema
      while validation stays strict.
    - Reasoning settings are sent only to the ``openai`` provider.
    """

    if config is None or config.mode == ExecutionMode.OFFLINE:
        raise RuntimeError(
            "SDK Agent construction requires "
            "an explicit model execution mode."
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

    if config.provider == "ollama":
        if model is None:
            model = make_sdk_model(
                config,
                make_model_client(config, config.limits.operation_timeout_seconds),
            )
        if output_type is not None and output_type is not str:
            output_type = make_relaxed_output_schema(output_type)

    # Ollama: temperature 0 makes small local models copy validated values (such
    # as source locators) more faithfully and makes runs more repeatable.
    settings = ModelSettings(
        max_tokens=config.limits.max_output_tokens,
        temperature=0,
        parallel_tool_calls=False,
    )
    if config.provider == "openai":
        settings = ModelSettings(
            max_tokens=config.limits.max_output_tokens,
            reasoning=Reasoning(effort=config.reasoning_effort),
            parallel_tool_calls=False,
        )

    return Agent(
        name=name,
        model=model if model is not None else config.model,
        instructions=instructions,
        output_type=output_type,
        tools=list(tools) if tools is not None else [],
        model_settings=settings,
    )
