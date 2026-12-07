"""Persist run-scoped evidence and workflow checkpoints in local SQLite.

The store owns stable evidence IDs, deduplication, parameterized queries, and
run-scope isolation. It does not decide whether a source supports a claim. SQLite
is appropriate for this teaching app, not a claim of distributed durable execution
or production tenant isolation.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

from common.schemas import EvidenceRecord, RunState, SourceRecord


class EvidenceStore:
    """Transactional local evidence/checkpoint repository for one application."""

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(path)
        self.connection.execute("PRAGMA foreign_keys=ON")
        self.connection.executescript("""
            CREATE TABLE IF NOT EXISTS evidence (
              run_id TEXT NOT NULL, evidence_id TEXT NOT NULL, fingerprint TEXT NOT NULL,
              source_json TEXT NOT NULL, task_ids_json TEXT NOT NULL,
              PRIMARY KEY(run_id, evidence_id), UNIQUE(run_id, fingerprint));
            CREATE TABLE IF NOT EXISTS checkpoints (
              run_id TEXT PRIMARY KEY, state_json TEXT NOT NULL);
        """)

    def close(self) -> None:
        self.connection.close()

    def add(self, run_id: str, source: SourceRecord, task_ids: list[str]) -> EvidenceRecord:
        """Insert idempotently; a duplicate source keeps its original ID."""

        fingerprint = hashlib.sha256(f"{source.uri}|{source.locator}|{source.excerpt}".encode()).hexdigest()
        row = self.connection.execute("SELECT evidence_id, source_json, task_ids_json FROM evidence WHERE run_id=? AND fingerprint=?", (run_id, fingerprint)).fetchone()
        if row:
            return EvidenceRecord(run_id=run_id, evidence_id=row[0], source=SourceRecord.model_validate_json(row[1]), task_ids=json.loads(row[2]))
        number = self.connection.execute("SELECT COUNT(*) FROM evidence WHERE run_id=?", (run_id,)).fetchone()[0] + 1
        evidence_id = f"E{number:03d}"
        self.connection.execute("INSERT INTO evidence VALUES (?, ?, ?, ?, ?)", (run_id, evidence_id, fingerprint, source.model_dump_json(), json.dumps(task_ids)))
        self.connection.commit()
        return EvidenceRecord(run_id=run_id, evidence_id=evidence_id, source=source, task_ids=task_ids)

    def get(self, run_id: str, evidence_id: str) -> EvidenceRecord | None:
        row = self.connection.execute("SELECT source_json, task_ids_json FROM evidence WHERE run_id=? AND evidence_id=?", (run_id, evidence_id)).fetchone()
        return None if row is None else EvidenceRecord(run_id=run_id, evidence_id=evidence_id, source=SourceRecord.model_validate_json(row[0]), task_ids=json.loads(row[1]))

    def list(self, run_id: str) -> list[EvidenceRecord]:
        rows = self.connection.execute("SELECT evidence_id, source_json, task_ids_json FROM evidence WHERE run_id=? ORDER BY evidence_id", (run_id,)).fetchall()
        return [EvidenceRecord(run_id=run_id, evidence_id=row[0], source=SourceRecord.model_validate_json(row[1]), task_ids=json.loads(row[2])) for row in rows]

    def checkpoint(self, state: RunState) -> None:
        """Atomically replace the latest serialized state for a run."""

        self.connection.execute("INSERT INTO checkpoints VALUES (?, ?) ON CONFLICT(run_id) DO UPDATE SET state_json=excluded.state_json", (state.run_id, state.model_dump_json()))
        self.connection.commit()

    def resume(self, run_id: str) -> RunState | None:
        row = self.connection.execute("SELECT state_json FROM checkpoints WHERE run_id=?", (run_id,)).fetchone()
        return None if row is None else RunState.model_validate_json(row[0])

    def render_references(self, run_id: str, evidence_ids: list[str]) -> list[str]:
        """Resolve stored IDs in code so the writer cannot invent source URLs."""

        references = []
        for evidence_id in evidence_ids:
            record = self.get(run_id, evidence_id)
            if record:
                references.append(f"[{evidence_id}] {record.source.title} — {record.source.uri}")
        return references
