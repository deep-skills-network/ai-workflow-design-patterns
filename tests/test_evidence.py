"""Evidence tests: IDs stay stable and records cannot cross run boundaries."""

from pathlib import Path
from common.schemas import SourceRecord
from deep_research.evidence_store import EvidenceStore

def source(): return SourceRecord(uri="fixture://x",title="Synthetic",excerpt="Evidence",provenance="test fixture",source_kind="fixture",supports=["tag"])
def test_stable_dedup_and_cross_run_isolation(tmp_path:Path):
    store=EvidenceStore(tmp_path/"x.db")
    try:
        a=store.add("run-a",source(),["T"]); b=store.add("run-a",source(),["T"]); c=store.add("run-b",source(),["T"])
        assert a.evidence_id==b.evidence_id==c.evidence_id=="E001"; assert store.get("run-b",a.evidence_id).run_id=="run-b"; assert store.get("other","E001") is None
    finally: store.close()
