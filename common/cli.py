"""Shared command-line conventions for every runnable lesson.

Centralizing mode selection prevents individual demos from silently interpreting
`--offline`, paid `--openai`, and the deprecated `--local` alias differently.
"""

from __future__ import annotations

import argparse
import warnings

from common.schemas import ExecutionMode


def add_mode_flags(parser: argparse.ArgumentParser, live: bool = False) -> None:
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--offline", action="store_true", help="deterministic, no-network fixtures (default)")
    group.add_argument("--openai", action="store_true", help="paid GPT-6 Luna inference with fixtures")
    group.add_argument("--local", action="store_true", help="deprecated alias for --openai; still paid")
    if live:
        group.add_argument("--live", action="store_true", help="paid inference plus free public adapters")


def selected_mode(args: argparse.Namespace) -> ExecutionMode:
    """Return exactly one explicit execution mode; offline is the safe default."""

    if getattr(args, "local", False):
        warnings.warn("--local is deprecated and now means paid hosted --openai; it is not a local model", stacklevel=2)
        return ExecutionMode.OPENAI
    if getattr(args, "live", False):
        return ExecutionMode.LIVE
    if getattr(args, "openai", False):
        return ExecutionMode.OPENAI
    return ExecutionMode.OFFLINE


def teaching_header(pattern: str, business_problem: str, control_owner: str = "Python application") -> None:
    """Make the lesson context and execution owner visible in demo output."""

    print("OFFLINE / SIMULATED")
    print(f"Pattern: {pattern}\nBusiness problem: {business_problem}\nControl owner: {control_owner}")
