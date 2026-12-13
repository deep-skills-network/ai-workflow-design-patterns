"""Offline tests for provider selection and the Ollama schema adapter.

- Purpose: prove that ``MODEL_PROVIDER`` selects the right backend settings and
  that ``relax_json_schema`` produces schemas Ollama 0.31.2 can compile, without
  needing a running Ollama server or an OpenAI key.
- Covers normal cases (provider defaults, pattern rewriting), boundaries
  (unanchored or unsafe patterns, field names that look like keywords) and
  failures (unknown provider, bad timeout, missing OpenAI key).
- ``monkeypatch`` isolates environment variables; ``load_dotenv(override=False)``
  never overrides them, so the local ``.env`` cannot leak into these tests.
"""

from __future__ import annotations

import pytest

from common import model_config
from common.model_config import (
    DEFAULT_OLLAMA_BASE_URL,
    DEFAULT_OLLAMA_MODEL,
    load_model_config,
    relax_json_schema,
    translate_pattern_for_ollama,
)
from common.schemas import ExecutionMode


@pytest.fixture
def ollama_env(monkeypatch):
    """Select the Ollama provider with its defaults (no overrides)."""

    monkeypatch.setenv("MODEL_PROVIDER", "ollama")
    for name in ("OLLAMA_BASE_URL", "OLLAMA_MODEL", "OLLAMA_OPERATION_TIMEOUT_SECONDS"):
        monkeypatch.setenv(name, "")
    return monkeypatch


def test_ollama_provider_defaults_need_no_api_key(ollama_env):
    """Ollama runs without OPENAI_API_KEY and gets local defaults."""

    ollama_env.setenv("OPENAI_API_KEY", "")
    config = load_model_config(ExecutionMode.OPENAI)
    assert config.provider == "ollama"
    assert config.model == DEFAULT_OLLAMA_MODEL
    assert config.base_url == DEFAULT_OLLAMA_BASE_URL
    assert config.limits.operation_timeout_seconds == 120


def test_ollama_overrides_are_respected(ollama_env):
    """Model, endpoint and timeout come from the environment when set."""

    ollama_env.setenv("OLLAMA_MODEL", "qwen3:8b")
    ollama_env.setenv("OLLAMA_BASE_URL", "http://gpu-box:11434/v1/")
    ollama_env.setenv("OLLAMA_OPERATION_TIMEOUT_SECONDS", "45")
    config = load_model_config(ExecutionMode.OPENAI)
    assert config.model == "qwen3:8b"
    assert config.base_url == "http://gpu-box:11434/v1"
    assert config.limits.operation_timeout_seconds == 45


def test_ollama_timeout_must_be_numeric(ollama_env):
    ollama_env.setenv("OLLAMA_OPERATION_TIMEOUT_SECONDS", "slow")
    with pytest.raises(ValueError):
        load_model_config(ExecutionMode.OPENAI)


def test_unknown_provider_is_rejected(monkeypatch):
    """A typo must not silently fall back to paid inference."""

    monkeypatch.setenv("MODEL_PROVIDER", "olama")
    with pytest.raises(ValueError):
        load_model_config(ExecutionMode.OPENAI)


def test_openai_provider_still_requires_key(monkeypatch):
    monkeypatch.setenv("MODEL_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    with pytest.raises(RuntimeError):
        load_model_config(ExecutionMode.OPENAI)


@pytest.mark.parametrize(
    ("pattern", "expected"),
    [
        (r"^C\d+$", "^C[0-9]+$"),
        (r"^E\d{3,}$", "^E[0-9]{3,}$"),
        (r"^[a-z][a-z0-9_]{2,63}$", r"^[a-z][a-z0-9_]{2,63}$"),
        (r"^\w+$", "^[A-Za-z0-9_]+$"),
        (r"C\d+", None),  # unanchored: Ollama rejects it
        (r"^\s+$", None),  # unsupported shorthand stays unsafe
        (r"^[\d_]+$", None),  # shorthand inside a class would nest brackets
    ],
)
def test_translate_pattern_for_ollama(pattern, expected):
    assert translate_pattern_for_ollama(pattern) == expected


def test_relax_json_schema_drops_lengths_and_keeps_shape():
    schema = {
        "type": "object",
        "additionalProperties": False,
        "required": ["claim_id", "pattern"],
        "properties": {
            "claim_id": {"type": "string", "pattern": r"^C\d+$", "maxLength": 10},
            # A field *named* pattern is a property, not the keyword.
            "pattern": {"type": "string", "minLength": 1, "maxLength": 2000},
            "items": {"type": "array", "items": {"type": "string"}, "maxItems": 20},
        },
    }
    relaxed = relax_json_schema(schema)
    claim = relaxed["properties"]["claim_id"]
    assert claim["pattern"] == "^C[0-9]+$"
    assert "maxLength" not in claim
    assert "pattern" in relaxed["properties"]
    assert "maxLength" not in relaxed["properties"]["pattern"]
    assert "Constraints: minLength=1, maxLength=2000" in relaxed["properties"]["pattern"]["description"]
    assert relaxed["properties"]["items"]["maxItems"] == 20
    assert relaxed["required"] == ["claim_id", "pattern"]
    # The input is not mutated.
    assert schema["properties"]["claim_id"]["maxLength"] == 10


def test_relaxed_output_schema_still_validates_strictly():
    """Generation is relaxed; Python validation keeps every constraint."""

    from agents.exceptions import ModelBehaviorError
    from pydantic import BaseModel, Field

    class Claim(BaseModel):
        claim_id: str = Field(pattern=r"^C\d+$")

    wrapped = model_config.make_relaxed_output_schema(Claim)
    assert wrapped.json_schema()["properties"]["claim_id"]["pattern"] == "^C[0-9]+$"
    assert wrapped.validate_json('{"claim_id": "C1"}') == Claim(claim_id="C1")
    with pytest.raises(ModelBehaviorError):
        wrapped.validate_json('{"claim_id": "observability"}')
