"""Retrieve bounded text from explicitly approved documentation hosts.

This is a constrained adapter, not a general web browser or search engine. URL
policy is checked before I/O, redirects are disabled because their destinations
would need fresh validation, and response/text sizes are bounded. Production
deployment should also enforce network-level egress and DNS controls.
"""

from __future__ import annotations

from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

ALLOWED_HOSTS = {"opentelemetry.io", "openai.github.io", "developers.openai.com"}


def validate_public_url(url: str) -> None:
    """Reject non-HTTPS, credentialed, unexpected-port, or non-allowlisted URLs."""

    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS or parsed.port not in (None, 443) or parsed.username or parsed.password:
        raise ValueError("URL is outside the approved HTTPS documentation policy")


async def fetch_document(url: str, client: httpx.AsyncClient | None = None, max_bytes: int = 250_000) -> str:
    """Fetch one approved page; injectable clients keep tests off the network."""

    validate_public_url(url)
    owns = client is None
    client = client or httpx.AsyncClient(timeout=10, follow_redirects=False)
    try:
        response = await client.get(url, headers={"User-Agent": "ai-workflow-teaching-repository/0.1"})
        if response.is_redirect:
            raise ValueError("redirects are disabled and must be revalidated explicitly")
        response.raise_for_status()
        if len(response.content) > max_bytes:
            raise ValueError("response exceeds size limit")
        return BeautifulSoup(response.text, "html.parser").get_text(" ", strip=True)[:20_000]
    finally:
        if owns:
            await client.aclose()
