import io
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient
from app.main import app
from app.services import asr

client = TestClient(app)


def test_audio_transcribe_missing_groq_credentials(monkeypatch):
    monkeypatch.setenv("SYNC_ASR_PROVIDER", "groq")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    r = client.post("/audio/transcribe", files={"file": ("a.wav", b"fakewav", "audio/wav")})
    assert r.status_code == 503
    assert "GROQ_API_KEY" in r.json()["detail"]


class _FakeResponse:
    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload
        self.text = text

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


def test_groq_timeout_maps_to_422(monkeypatch, tmp_path):
    monkeypatch.setenv("SYNC_ASR_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    p = tmp_path / "a.wav"
    p.write_bytes(b"RIFFfake")

    class _Timeout(Exception):
        pass

    import httpx

    def fake_post(*args, **kwargs):
        raise httpx.TimeoutException("timeout")

    monkeypatch.setattr(httpx, "post", fake_post)
    with pytest.raises(asr.ASRTranscriptionError):
        asr.transcribe_audio(p, language="en")


def test_groq_rate_limit(monkeypatch, tmp_path):
    monkeypatch.setenv("SYNC_ASR_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    p = tmp_path / "a.wav"
    p.write_bytes(b"RIFFfake")
    import httpx

    monkeypatch.setattr(httpx, "post", lambda *a, **k: _FakeResponse(429, {"error": {"message": "rate limited"}}))
    with pytest.raises(asr.ASRTranscriptionError) as e:
        asr.transcribe_audio(p, language="en")
    assert "rate limit" in str(e.value).lower()


def test_groq_malformed_response(monkeypatch, tmp_path):
    monkeypatch.setenv("SYNC_ASR_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    p = tmp_path / "a.wav"
    p.write_bytes(b"RIFFfake")
    import httpx

    monkeypatch.setattr(httpx, "post", lambda *a, **k: _FakeResponse(200, ValueError("bad json")))
    with pytest.raises(asr.ASRTranscriptionError):
        asr.transcribe_audio(p, language="en")


def test_groq_empty_transcript(monkeypatch, tmp_path):
    monkeypatch.setenv("SYNC_ASR_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    p = tmp_path / "a.wav"
    p.write_bytes(b"RIFFfake")
    import httpx

    monkeypatch.setattr(httpx, "post", lambda *a, **k: _FakeResponse(200, {"text": "   "}))
    with pytest.raises(asr.ASRTranscriptionError) as e:
        asr.transcribe_audio(p, language="en")
    assert "no speech" in str(e.value).lower()


def test_invalid_audio_empty_and_bad_extension():
    r = client.post("/audio/transcribe", files={"file": ("empty.wav", b"", "audio/wav")})
    assert r.status_code == 400
    r = client.post("/audio/transcribe", files={"file": ("x.txt", b"abc", "text/plain")})
    assert r.status_code == 415


def test_missing_sign_animation_and_invalid_recording_reference():
    r = client.get("/signs/DOES_NOT_EXIST/animation")
    assert r.status_code == 404
    # valid label but invalid recording id
    r = client.get("/signs/HELLO/animation?recording_id=NOPE")
    assert r.status_code == 404


def test_voice_note_cleans_temp_file_on_error(monkeypatch, tmp_path):
    # force transcription error and ensure cleanup is called
    monkeypatch.setenv("SYNC_ASR_PROVIDER", "groq")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    captured = {}

    real_cleanup = __import__("app.services.audio", fromlist=["cleanup_tmp"]).cleanup_tmp

    def spy_cleanup(path):
        captured["path"] = path
        return real_cleanup(path)

    monkeypatch.setattr("app.main.cleanup_tmp", spy_cleanup)
    r = client.post("/voice-notes/translate", files={"file": ("a.wav", b"fakewav", "audio/wav")})
    assert r.status_code == 503
    assert "path" in captured
    assert captured["path"] is not None
    assert not captured["path"].exists()
