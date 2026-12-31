import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_phrase_order_preserved():
    r = client.post('/speech/translate', json={'text': 'hello good morning'})
    assert r.status_code == 200
    d = r.json()['translation']
    assert d['gloss_sequence'] == ['HELLO', 'GOOD MORNING']
    assert d['unsupported_tokens'] == []
    assert d['status'] == 'matched'


def test_unsupported_token_reported():
    r = client.post('/speech/translate', json={'text': 'hello good morning please'})
    assert r.status_code == 200
    d = r.json()['translation']
    assert d['gloss_sequence'] == ['HELLO', 'GOOD MORNING']
    assert d['unsupported_tokens'] == ['please']
    assert d['status'] == 'partial'
    glosses = [g['gloss'] for g in d['gloss_entries']]
    assert 'PLEASE' in glosses


def test_punctuation_does_not_break_matching():
    r = client.post('/speech/translate', json={'text': 'please, hello!'})
    assert r.status_code == 200
    d = r.json()['translation']
    assert d['gloss_sequence'] == ['HELLO']
    assert d['unsupported_tokens'] == ['please']
    assert d['status'] == 'partial'


def test_overlapping_alias_prefers_longest_phrase():
    # "good morning" should be matched as one phrase, not split.
    r = client.post('/speech/translate', json={'text': 'good morning'})
    assert r.status_code == 200
    d = r.json()['translation']
    assert d['gloss_sequence'] == ['GOOD MORNING']
    assert len(d['sign_units']) == 1


def test_structured_gloss_fields_present():
    r = client.post('/speech/translate', json={'text': 'hello'})
    assert r.status_code == 200
    d = r.json()['translation']
    assert 'gloss_sequence' in d
    assert 'gloss_entries' in d
    assert 'unsupported_tokens' in d
    assert d['gloss_entries'][0]['validation_status']
    assert d['gloss_entries'][0]['provenance']


def test_missing_sign_returns_404():
    r = client.post('/translate', json={'text': 'goodbye'})
    assert r.status_code == 404


def test_invalid_audio_empty():
    r = client.post('/audio/transcribe', files={'file': ('empty.wav', b'', 'audio/wav')})
    assert r.status_code == 400


def test_invalid_audio_bad_extension():
    r = client.post('/audio/transcribe', files={'file': ('x.txt', b'abc', 'text/plain')})
    assert r.status_code == 415


def test_question_negation_interpretation():
    r = client.post('/speech/translate', json={'text': 'can you not help me tomorrow'})
    assert r.status_code == 200
    body = r.json()
    it = body['interpretation']
    assert it['question'] is True
    assert it['negation'] is True
    assert 'tomorrow' in it['time_references']
    assert body['translation']['status'] == 'unsupported'


def test_existing_translate_endpoint():
    r = client.post('/translate', json={'text': 'hello'})
    assert r.status_code == 200
    d = r.json()
    assert d['status'] == 'matched'
    assert d['gloss_sequence'] == ['HELLO']
