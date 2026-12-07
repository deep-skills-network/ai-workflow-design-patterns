"""Baseline tests keep scripted output, evidence, and authored review separate."""

from __future__ import annotations

import json
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError


ROOT = Path(__file__).resolve().parents[1]


def load_baseline_module():
    path = ROOT / "demos/00_baseline.py"
    spec = importlib.util.spec_from_file_location("baseline_demo", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_offline_baseline_uses_separate_response_and_source_fixtures() -> None:
    response = json.loads((ROOT / "fixtures/baseline_model_response.json").read_text(encoding="utf-8"))
    review = json.loads((ROOT / "fixtures/baseline_claim_review.json").read_text(encoding="utf-8"))
    source = (ROOT / "fixtures/sample_documents/baseline_java_source.txt").read_text(encoding="utf-8")

    claim_ids = {claim["claim_id"] for claim in response["response"]["claims"]}
    assert claim_ids == {item["claim_id"] for item in review["reviews"]}
    supported = [item for item in review["reviews"] if item["verdict"] == "supported"]
    unsupported = [item for item in review["reviews"] if item["verdict"] == "unsupported"]
    assert supported and unsupported
    assert all(item["supporting_quote"] in source for item in supported)
    assert all(item["supporting_quote"] is None for item in unsupported)


def test_offline_baseline_cli_separates_execution_from_inspection() -> None:
    completed = subprocess.run(
        [sys.executable, "demos/00_baseline.py", "--offline"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
        timeout=10,
    )
    assert completed.returncode == 0, completed.stderr
    output = completed.stdout
    assert "BASELINE APPLICATION EXECUTION" in output
    assert "Business question:" in output
    assert "Model instructions:" in output
    assert "one prompt -> one model response" in output
    assert "EDUCATIONAL EVIDENCE-INSPECTION EXERCISE" in output
    assert "[C3] UNSUPPORTED" in output
    assert "mark the baseline UNTRUSTED" in output
    assert "Containment gap:" in output
    assert "Actual elapsed execution time:" in output
    assert "Simulated usage:" in output
    assert "prompt chain with an explicit gate" in output


def test_baseline_report_rejects_duplicate_claim_ids() -> None:
    baseline = load_baseline_module()
    with pytest.raises(ValidationError, match="claim IDs must be unique"):
        baseline.BaselineReport.model_validate(
            {
                "summary": "Synthetic summary",
                "claims": [
                    {"claim_id": "C1", "text": "First claim"},
                    {"claim_id": "C1", "text": "Duplicate claim"},
                ],
                "recommendation": "Synthetic recommendation",
                "limitations": ["Synthetic limitation"],
            }
        )


def test_claim_review_contract_requires_consistent_quote() -> None:
    baseline = load_baseline_module()
    with pytest.raises(ValidationError, match="require a supporting quote"):
        baseline.ClaimReview.model_validate(
            {
                "claim_id": "C1",
                "verdict": "supported",
                "supporting_quote": None,
                "reason": "Synthetic reason",
            }
        )


def test_missing_fixture_has_actionable_error() -> None:
    baseline = load_baseline_module()
    with pytest.raises(RuntimeError, match="required fixture is missing"):
        baseline.load_json_fixture("fixtures/does-not-exist.json")
