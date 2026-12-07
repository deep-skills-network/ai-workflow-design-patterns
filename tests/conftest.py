"""Suite-wide safety fixtures for deterministic, free offline tests."""

import socket
import pytest

@pytest.fixture(autouse=True)
def block_network(monkeypatch):
    """Fail immediately if default tests accidentally attempt a real connection."""

    def denied(*args,**kwargs): raise AssertionError("network access is forbidden in default tests")
    monkeypatch.setattr(socket,"create_connection",denied)
