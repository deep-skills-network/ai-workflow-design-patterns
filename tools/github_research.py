"""Read a bounded subset of public GitHub repository metadata.

Owner/repository identifiers are validated before constructing the fixed REST URL.
The adapter exposes no write endpoints. Stars and activity are context, not proof
that a project fits an enterprise workload.
"""

from __future__ import annotations

import re
import httpx

_IDENTIFIER = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")


async def repository_metadata(owner: str, repository: str, client: httpx.AsyncClient | None = None) -> dict:
    """Return selected public fields while allowing a mock client in tests."""

    if not _IDENTIFIER.fullmatch(owner) or not _IDENTIFIER.fullmatch(repository):
        raise ValueError("invalid repository identifier")
    owns = client is None
    client = client or httpx.AsyncClient(timeout=10, follow_redirects=False)
    try:
        response = await client.get(f"https://api.github.com/repos/{owner}/{repository}", headers={"Accept": "application/vnd.github+json", "User-Agent": "ai-workflow-teaching-repository/0.1"})
        response.raise_for_status()
        data = response.json()
        return {key: data.get(key) for key in ("html_url", "description", "stargazers_count", "updated_at", "default_branch")}
    finally:
        if owns:
            await client.aclose()
