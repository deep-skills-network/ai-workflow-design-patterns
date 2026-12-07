"""Contract tests: malformed or unauthorized values fail at typed boundaries."""

import pytest
from pydantic import ValidationError
from common.schemas import ResearchRequest, RouteDecision

def test_contracts_forbid_extra_and_invalid_enum():
    with pytest.raises(ValidationError): ResearchRequest(question="ok question",unexpected=True)
    with pytest.raises(ValidationError): RouteDecision(route="shell",reason="no")

def test_sanitizes_control_characters():
    assert "\x00" not in ResearchRequest(question="hello\x00 world").question
