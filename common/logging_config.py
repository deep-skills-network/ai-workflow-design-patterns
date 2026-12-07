"""Local run-correlated logging with a minimal defensive redaction layer.

Redaction is defense in depth, not permission to log secrets or full untrusted
payloads. Callers should log stable codes, IDs, counters, and sanitized context.
"""

from __future__ import annotations

import logging
from pathlib import Path


class RedactingFilter(logging.Filter):
    """Replace an entire suspicious message rather than leaking partial secrets."""

    def filter(self, record: logging.LogRecord) -> bool:
        text = record.getMessage()
        if "sk-" in text or "OPENAI_API_KEY" in text:
            record.msg = "[REDACTED SENSITIVE LOG MESSAGE]"
            record.args = ()
        return True


def configure_logging(log_path: Path, level: str = "INFO") -> logging.Logger:
    """Create the teaching app's local diagnostic logger at an explicit path."""

    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("deep_research")
    logger.handlers.clear()
    logger.setLevel(level.upper())
    handler = logging.FileHandler(log_path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s level=%(levelname)s %(message)s"))
    handler.addFilter(RedactingFilter())
    logger.addHandler(handler)
    return logger
