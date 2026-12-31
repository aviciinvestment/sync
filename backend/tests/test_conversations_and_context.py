from __future__ import annotations

import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient

from app.db import is_database_available
from app.main import app
from app.services.context import interpret_text
from app.services.nsl_translation import translate_to_sign_units

client = TestClient(app)


def test_context_resolves_there_to_bank_and_reaches_gloss_pipeline():
    prior = [{"text": "I went to the bank yesterday."}]
    interp = interpret_text("I deposited some money there.", prior)
    assert interp.context_used is True
    assert any("there -> bank" in r for r in interp.resolved_references)
    # Resolved meaning must be clean text without bracketed metadata
    assert "[Context:" not in interp.resolved_meaning
    assert "bank" in interp.resolved_meaning.lower()

    res = translate_to_sign_units(interp)
    ctx_res = res["context_resolution"]
    assert ctx_res["context_used"] is True
    assert "bank" in ctx_res["gloss_input_text"].lower()
    assert "context" not in res["unsupported_tokens"]
    assert "location" not in res["unsupported_tokens"]


def test_context_disambiguates_bank_as_financial_institution():
    prior = [{"text": "I need to deposit some money into my account."}]
    interp = interpret_text("I am going to the bank.", prior)
    assert interp.context_used is True
    assert any("financial institution" in r for r in interp.resolved_references)
    assert not any("insufficient context" in a.lower() for a in interp.ambiguities)


def test_ambiguous_bank_without_context_preserves_uncertainty():
    interp = interpret_text("I am going to the bank.", [])
    assert interp.context_used is False
    assert any("bank" in a.lower() and "insufficient context" in a.lower() for a in interp.ambiguities)


def test_pronoun_there_without_prior_location_reports_ambiguity():
    interp = interpret_text("I went there yesterday.", [])
    assert interp.context_used is False
    assert any("there" in a.lower() for a in interp.ambiguities)


def test_conversations_lifecycle_persistence_and_isolation():
    if not is_database_available():
        pytest.skip("PostgreSQL database not reachable")

    conv_a = None
    conv_b = None
    try:
        # 1. Create two independent conversations
        ra = client.post("/conversations", json={})
        assert ra.status_code == 201
        conv_a = ra.json()["id"]

        rb = client.post("/conversations", json={})
        assert rb.status_code == 201
        conv_b = rb.json()["id"]
        assert conv_a != conv_b

        # 2. Post first message to A (auto-generates title)
        m1 = client.post(f"/conversations/{conv_a}/messages", data={"text": "I went to the bank yesterday."})
        assert m1.status_code == 200

        # 3. Follow-up message in A should resolve 'there' -> bank
        m2 = client.post(f"/conversations/{conv_a}/messages", data={"text": "I deposited some money there."})
        assert m2.status_code == 200
        m2_body = m2.json()
        assert m2_body["interpretation"]["context_used"] is True
        assert any("there -> bank" in r for r in m2_body["interpretation"]["resolved_references"])
        assert "bank" in m2_body["translation"]["context_resolution"]["gloss_input_text"].lower()

        # 4. Same follow-up in fresh B must NOT inherit A's bank context (isolation!)
        mb = client.post(f"/conversations/{conv_b}/messages", data={"text": "I deposited some money there."})
        assert mb.status_code == 200
        mb_body = mb.json()
        assert mb_body["interpretation"]["context_used"] is False
        assert not any("there -> bank" in r for r in mb_body["interpretation"]["resolved_references"])
        assert any("there" in a.lower() for a in mb_body["interpretation"]["ambiguities"])

        # 5. Retrieve A and confirm persistence + auto-title + message count
        ga = client.get(f"/conversations/{conv_a}")
        assert ga.status_code == 200
        detail_a = ga.json()
        assert len(detail_a["messages"]) == 2
        assert "went to the bank" in detail_a["title"].lower()

        # 6. List conversations includes A and B with accurate counts
        gl = client.get("/conversations")
        assert gl.status_code == 200
        by_id = {c["id"]: c for c in gl.json()["conversations"]}
        assert by_id[conv_a]["message_count"] == 2
        assert by_id[conv_b]["message_count"] == 1

        # 7. Rename A and confirm persistence
        rn = client.patch(f"/conversations/{conv_a}", json={"title": "Bank visit"})
        assert rn.status_code == 200
        assert rn.json()["title"] == "Bank visit"

        # 8. Rename missing conversation returns 404 (not 500)
        rn404 = client.patch("/conversations/does-not-exist-id", json={"title": "Nope"})
        assert rn404.status_code == 404

        # 9. Delete A & B and verify 404 after deletion
        da = client.delete(f"/conversations/{conv_a}")
        assert da.status_code == 200
        assert client.get(f"/conversations/{conv_a}").status_code == 404
        conv_a = None

        db = client.delete(f"/conversations/{conv_b}")
        assert db.status_code == 200
        assert client.get(f"/conversations/{conv_b}").status_code == 404
        conv_b = None
    finally:
        if conv_a:
            client.delete(f"/conversations/{conv_a}")
        if conv_b:
            client.delete(f"/conversations/{conv_b}")
