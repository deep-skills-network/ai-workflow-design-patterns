"""Discover scholarly publication metadata through the public Crossref API.

Crossref results help locate papers; titles, DOI records, and abstract availability
do not establish experimental findings. Returned items are therefore explicitly
marked `metadata_only` and must not be used as claim evidence by themselves.
"""

from __future__ import annotations

import httpx


async def discover_publications(query: str, client: httpx.AsyncClient | None = None, rows: int = 3) -> list[dict]:
    """Run a bounded discovery query with an injectable HTTP client."""

    query = query.strip()
    if not query or len(query) > 200 or not 1 <= rows <= 5:
        raise ValueError("bounded query and result count required")
    owns = client is None
    client = client or httpx.AsyncClient(timeout=10, follow_redirects=False)
    try:
        response = await client.get("https://api.crossref.org/works", params={"query": query, "rows": rows}, headers={"User-Agent": "ai-workflow-teaching-repository/0.1 (mailto:example@example.invalid)"})
        response.raise_for_status()
        items = response.json()["message"]["items"]
        return [{"doi": item.get("DOI"), "title": (item.get("title") or [None])[0], "published": item.get("published"), "abstract_available": bool(item.get("abstract")), "metadata_only": True} for item in items]
    finally:
        if owns:
            await client.aclose()
