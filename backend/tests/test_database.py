from __future__ import annotations

import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

pytest.importorskip("prisma")

from app import dataset  # noqa: E402
from app.db import get_client, is_database_available, run_db  # noqa: E402


@pytest.fixture(autouse=True)
def clear_dataset_cache():
    dataset._CACHE.clear()
    yield
    dataset._CACHE.clear()


def test_postgres_tables_populated_via_prisma():
    if not is_database_available():
        pytest.skip("PostgreSQL database not reachable")

    client = get_client()

    async def _counts():
        return {
            "recordings": await client.recording.count(),
            "signs": await client.sign.count(),
            "landmarks": await client.recordinglandmarks.count(),
            "hello_sign": await client.sign.find_first(where={"signId": "NSL_GREETINGS_001"}),
        }

    result = run_db(_counts())
    assert result["recordings"] == 29
    assert result["signs"] >= 3
    assert result["landmarks"] >= 19
    assert result["hello_sign"] is not None
    assert result["hello_sign"].gloss == "HELLO"


def test_fastapi_endpoints_serve_from_database(monkeypatch, tmp_path):
    if not is_database_available():
        pytest.skip("PostgreSQL database not reachable")

    monkeypatch.setattr(dataset, "METADATA_FILE", tmp_path / "missing.jsonl")
    monkeypatch.setattr(dataset, "DICTIONARY_FILE", tmp_path / "missing.json")

    def deny_npz(*args, **kwargs):
        raise FileNotFoundError(str(args[0]) if args else "npz")

    monkeypatch.setattr(dataset.np, "load", deny_npz)

    data_raw = (BACKEND_DIR.parent / "data" / "raw").resolve()
    original_exists = Path.exists

    def fake_exists(self):
        try:
            if self.resolve().is_relative_to(data_raw):
                return False
        except Exception:
            pass
        return original_exists(self)

    monkeypatch.setattr(Path, "exists", fake_exists)

    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as client:
        signs_res = client.get("/signs")
        assert signs_res.status_code == 200
        labels = {s["label"] for s in signs_res.json()}
        assert {"HELLO", "GOOD_MORNING"} <= labels

        tr = client.post("/translate", json={"text": "hello"})
        assert tr.status_code == 200
        assert tr.json()["status"] == "matched"

        rec_id = tr.json()["sign_units"][0]["recording_id"]
        anim = client.get(f"/signs/HELLO/animation?recording_id={rec_id}")
        assert anim.status_code == 200
        body = anim.json()
        assert body["recording_id"] == rec_id
        assert body["frame_count"] == len(body["timestamps"])
        assert len(body["hands"]) == body["frame_count"]
