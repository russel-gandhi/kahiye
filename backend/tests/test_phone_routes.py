from xml.etree import ElementTree

import pytest
from fastapi.testclient import TestClient

from kahiye.api import app
from kahiye.phone import routes
from kahiye.phone.dialer import DailyLimit, signature_ok
from kahiye.settings import Settings


class FakeDialer:
    def __init__(self):
        self.calls = []

    async def call(self, to, twiml_url, status_url, time_limit):
        self.calls.append({"to": to, "url": twiml_url, "status": status_url, "limit": time_limit})
        return f"CA{len(self.calls)}"


def make_settings(**over) -> Settings:
    values = dict(
        twilio_account_sid="AC123",
        twilio_auth_token="secret",
        twilio_phone_number="+15550001111",
        public_base_url="https://kahiye.example",
        phone_admin_token="letmein",
        twilio_validate_signatures=False,
        gemini_api_key="",
        groq_api_key="",
    )
    values.update(over)
    return Settings(_env_file=None, **values)


@pytest.fixture
def env(monkeypatch):
    s = make_settings()
    dialer = FakeDialer()
    monkeypatch.setattr(routes, "settings", lambda: s)
    monkeypatch.setattr("kahiye.settings.settings", lambda: s)
    monkeypatch.setattr(routes, "_demo_limit", DailyLimit(2, 10))
    app.dependency_overrides[routes.get_dialer] = lambda: dialer
    routes.CONSULTS.clear()
    with TestClient(app) as client:
        yield client, s, dialer
    app.dependency_overrides.clear()
    routes.CONSULTS.clear()


PEOPLE = [
    {"name": "Dr Rao", "role": "doctor", "lang": "en", "phone": "+15550002222"},
    {"name": "Sunita", "role": "patient", "lang": "bho", "phone": "+919812345678"},
]


def relay_of(xml: str):
    return ElementTree.fromstring(xml).find("./Connect/ConversationRelay")


def test_phone_status_lists_phone_languages(env):
    client, _, _ = env
    body = client.get("/api/phone/status").json()
    assert body["configured"] and body["number"] == "+15550001111"
    langs = {x["code"]: x["phone_as"] for x in body["languages"]}
    assert langs["bho"] == "hi" and langs["en"] == "en" and "gu" not in langs


def test_starting_a_call_needs_the_admin_token_and_valid_numbers(env):
    client, _, dialer = env
    assert client.post("/api/phone/consults", json={"people": PEOPLE}).status_code == 401
    bad = [PEOPLE[0], {**PEOPLE[1], "phone": "9812345678"}]
    r = client.post("/api/phone/consults", json={"people": bad}, headers={"X-Kahiye-Admin": "letmein"})
    assert r.status_code == 400
    assert dialer.calls == []


def test_starting_a_call_dials_everyone_with_their_own_leg(env):
    client, _, dialer = env
    r = client.post("/api/phone/consults", json={"people": PEOPLE}, headers={"X-Kahiye-Admin": "letmein"})
    cid = r.json()["id"]
    assert [c["to"] for c in dialer.calls] == ["+15550002222", "+919812345678"]
    assert dialer.calls[1]["url"] == f"https://kahiye.example/twilio/leg/{cid}/patient-1"
    pc = routes.CONSULTS[cid]
    assert pc.consult.participants["patient-1"].lang == "hi"  # Bhojpuri -> Hindi on the phone

    leg = client.post(f"/twilio/leg/{cid}/patient-1", data={"CallSid": "CA2"})
    cr = relay_of(leg.text)
    assert cr.get("language") == "hi-IN"
    assert cr.get("url") == f"wss://kahiye.example/twilio/relay/{cid}/patient-1"


def test_phone_path_reports_not_configured(monkeypatch, env):
    client, _, _ = env
    s = make_settings(twilio_auth_token="")
    monkeypatch.setattr(routes, "settings", lambda: s)
    r = client.post("/api/phone/consults", json={"people": PEOPLE}, headers={"X-Kahiye-Admin": "letmein"})
    assert r.status_code == 503 and "Twilio not configured" in r.json()["detail"]


def test_inbound_call_is_the_labelled_judge_demo(env):
    client, _, _ = env
    r = client.post("/twilio/inbound", data={"From": "+14155550100", "CallSid": "CA9"})
    cr = relay_of(r.text)
    assert cr.get("language") == "en-IN"
    assert "simulated by AI" in cr.get("welcomeGreeting")
    pc = next(iter(routes.CONSULTS.values()))
    assert pc.npc is not None and pc.max_seconds == 300


def test_demo_calls_are_rate_limited(env):
    client, _, dialer = env
    for _ in range(2):
        assert client.post("/api/phone/demo-call", json={"phone": "+14155550100"}).status_code == 200
    assert client.post("/api/phone/demo-call", json={"phone": "+14155550100"}).status_code == 429
    assert len(dialer.calls) == 2 and dialer.calls[0]["limit"] == 330


def test_webhooks_reject_bad_signatures(monkeypatch, env):
    client, _, _ = env
    s = make_settings(twilio_validate_signatures=True)
    monkeypatch.setattr(routes, "settings", lambda: s)
    r = client.post("/twilio/inbound", data={"From": "+1"}, headers={"X-Twilio-Signature": "nope"})
    assert r.status_code == 403


def test_signature_check_accepts_a_real_twilio_signature():
    from twilio.request_validator import RequestValidator

    s = make_settings(twilio_validate_signatures=True)
    url, params = "https://kahiye.example/twilio/inbound", {"From": "+14155550100"}
    sig = RequestValidator("secret").compute_signature(url, params)
    assert signature_ok(s, url, params, sig)
    assert not signature_ok(s, url, {"From": "+1999"}, sig)


def test_two_legs_hear_each_other_over_relay_websockets(env):
    client, _, _ = env
    people = [
        {"name": "Dr Rao", "role": "doctor", "lang": "en", "phone": "+15550002222"},
        {"name": "Asha", "role": "health_worker", "lang": "en", "phone": "+15550003333"},
    ]
    cid = client.post("/api/phone/consults", json={"people": people}, headers={"X-Kahiye-Admin": "letmein"}).json()[
        "id"
    ]
    with (
        client.websocket_connect(f"/api/phone/consults/{cid}/events") as dash,
        client.websocket_connect(f"/twilio/relay/{cid}/doctor-0") as doctor,
        client.websocket_connect(f"/twilio/relay/{cid}/health_worker-1") as asha,
    ):
        assert dash.receive_json()["type"] == "participants"
        doctor.send_json({"type": "setup", "callSid": "CA1"})
        doctor.send_json({"type": "prompt", "voicePrompt": "How long has she had the pain?", "last": True})
        heard = asha.receive_json()
        assert heard == {
            "type": "text",
            "token": "Dr Rao: How long has she had the pain?",
            "last": True,
            "interruptible": True,
            "preemptible": False,
        }
        seen = [dash.receive_json()["type"] for _ in range(6)]
        assert "turn" in seen


def test_unknown_call_socket_is_closed(env):
    client, _, _ = env
    from starlette.websockets import WebSocketDisconnect

    with pytest.raises(WebSocketDisconnect), client.websocket_connect("/twilio/relay/nope/doctor") as ws:
        ws.receive_json()
