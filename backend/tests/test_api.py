from fastapi.testclient import TestClient
from livekit import api as lk

from kahiye.api import app
from kahiye.languages import registry
from kahiye.settings import settings

client = TestClient(app)


def test_health_and_status_work_without_keys():
    assert client.get("/api/health").json() == {"ok": True}
    assert set(client.get("/api/status").json()["keys"]) == {"sarvam", "llm", "bhashini", "twilio"}


def test_languages_lists_bhojpuri_as_experimental():
    langs = {lang["code"]: lang for lang in client.get("/api/languages").json()["languages"]}
    assert langs["bho"]["status"] == "experimental" and langs["kn"]["native"] == "ಕನ್ನಡ"


def test_token_creates_room_and_carries_metadata():
    r = client.post("/api/token", json={"name": "Dr Rao", "role": "doctor", "lang": "en"})
    assert r.status_code == 200
    body = r.json()
    assert len(body["room"]) == 6
    claims = lk.TokenVerifier(settings().livekit_api_key, settings().livekit_api_secret).verify(body["token"])
    assert claims.video.room == body["room"] and claims.video.room_join
    assert '"role": "doctor"' in claims.metadata


def test_token_joins_existing_room_code_sanitised():
    r = client.post("/api/token", json={"room": "abc-12!", "name": "Asha", "role": "health_worker", "lang": "auto"})
    assert r.json()["room"] == "ABC-12"


def test_token_rejects_bad_role_and_language():
    assert client.post("/api/token", json={"name": "x", "role": "admin"}).status_code == 400
    assert client.post("/api/token", json={"name": "x", "role": "doctor", "lang": "xx"}).status_code == 400


def test_speak_without_key_is_503():
    r = client.post("/api/speak", json={"text": "नमस्ते", "lang": "hi"})
    assert r.status_code == 503 and "key not set" in r.json()["detail"]


def test_bhojpuri_voice_does_not_silently_use_hindi(monkeypatch):
    import kahiye.api as api_module
    from kahiye.settings import Settings

    monkeypatch.setattr(
        api_module,
        "settings",
        lambda: Settings(
            _env_file=None,
            sarvam_api_key="configured",
            bhashini_user_id="",
            bhashini_api_key="",
            bhashini_pipeline_id="",
        ),
    )
    r = client.post("/api/speak", json={"text": "Test note", "lang": "bho"})
    assert r.status_code == 503 and "Bhashini key not set" in r.json()["detail"]


def test_sample_consultation_is_internally_consistent():
    sample = client.get("/api/sample").json()
    ids = [s["turn"]["id"] for s in sample["steps"]]
    assert ids == [f"L{i}" for i in range(1, len(ids) + 1)]
    speakers = {p["id"] for p in sample["participants"]} | {"kahiye"}
    for step in sample["steps"]:
        turn = step["turn"]
        assert turn["speaker_id"] in speakers and turn["lang"] in registry()
        for item in step.get("intake", {}).values():
            assert set(item["evidence"]) <= set(ids[: ids.index(turn["id"]) + 1])  # cites only the past
    for point in sample["summary"]["doctor_summary"]:
        assert set(point["evidence"]) <= set(ids)
    assert any(s.get("intervention") == "missing" for s in sample["steps"])
