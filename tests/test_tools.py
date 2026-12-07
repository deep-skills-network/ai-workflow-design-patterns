"""Tool-policy tests: rejected destinations cause zero external retrieval."""

import pytest
from tools.web_research import validate_public_url

@pytest.mark.parametrize("url",["http://opentelemetry.io/x","https://127.0.0.1/x","file:///etc/passwd","https://evil.example/x","https://user:pass@opentelemetry.io/x"])
def test_url_policy_rejects_unsafe_destinations(url):
    with pytest.raises(ValueError): validate_public_url(url)

def test_url_policy_accepts_approved_docs(): validate_public_url("https://opentelemetry.io/docs/")
