import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDIGUARD_DB", str(tmp_path / "test.db"))
    from fastapi.testclient import TestClient
    from main import app
    monkeypatch.delenv("MEDIGUARD_KEY", raising=False)
    monkeypatch.delenv("MEDIGUARD_SIGNUP_KEY", raising=False)
    monkeypatch.delenv("MEDIGUARD_VISION_API_KEY", raising=False)
    client = TestClient(app)
    token = client.post("/api/v1/patients").json()["data"]["token"]
    client.headers["Authorization"] = f"Bearer {token}"
    return client
