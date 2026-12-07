import base64
import json

import httpx
import pytest

from kahiye.languages import registry
from kahiye.providers import KeyNotSet, ProviderError
from kahiye.providers.bhashini import CONFIG_URL, Bhashini
from kahiye.providers.sarvam_text import SarvamText
from kahiye.settings import Settings
from kahiye.translator import Translator

COMPUTE_URL = "https://dhruva.example/services/inference/pipeline"


def fake_bhashini_server(calls: list):
    """Answers like Bhashini's documented config + compute responses."""

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        calls.append((str(request.url), dict(request.headers), body))
        task = body["pipelineTasks"][0]["taskType"]
        if str(request.url) == CONFIG_URL:
            return httpx.Response(
                200,
                json={
                    "pipelineResponseConfig": [{"taskType": task, "config": [{"serviceId": f"svc-{task}"}]}],
                    "pipelineInferenceAPIEndPoint": {
                        "callbackUrl": COMPUTE_URL,
                        "inferenceApiKey": {"name": "Authorization", "value": "inference-token"},
                    },
                },
            )
        if task == "asr":
            out = {"taskType": "asr", "output": [{"source": "तीन दिन से दरद बा"}], "audio": None}
        elif task == "translation":
            src = body["inputData"]["input"][0]["source"]
            out = {"taskType": "translation", "output": [{"source": src, "target": "Pain for three days"}]}
        else:
            audio = base64.b64encode(b"RIFF").decode()
            out = {"taskType": "tts", "output": None, "audio": [{"audioContent": audio}]}
        return httpx.Response(200, json={"pipelineResponse": [out]})

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def test_bhashini_translate_uses_config_then_compute_and_caches_config():
    calls = []
    b = Bhashini("user", "key", "pipe", client=fake_bhashini_server(calls))
    assert await b.translate("तीन दिन से", "bho", "en") == "Pain for three days"
    assert await b.translate("फेर से", "bho", "en") == "Pain for three days"
    urls = [c[0] for c in calls]
    assert urls.count(CONFIG_URL) == 1  # config cached
    compute = [c for c in calls if c[0] == COMPUTE_URL]
    assert compute[0][1]["authorization"] == "inference-token"
    assert compute[0][2]["pipelineTasks"][0]["config"]["serviceId"] == "svc-translation"
    config_headers = calls[0][1]
    assert config_headers["userid"] == "user" and config_headers["ulcaapikey"] == "key"


async def test_bhashini_asr_and_tts():
    b = Bhashini("user", "key", "pipe", client=fake_bhashini_server([]))
    assert await b.transcribe(b"wavbytes", "bho") == "तीन दिन से दरद बा"
    assert await b.speak("नमस्ते", "bho") == b"RIFF"


async def test_bhashini_without_keys_says_key_not_set():
    with pytest.raises(KeyNotSet):
        await Bhashini("", "", "").translate("x", "bho", "en")


async def test_bhashini_bad_response_is_a_provider_error():
    client = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={})))
    with pytest.raises(ProviderError):
        await Bhashini("u", "k", "p", client=client).translate("x", "bho", "en")


async def test_sarvam_without_key_says_key_not_set():
    with pytest.raises(KeyNotSet):
        await SarvamText("").translate("x", "hi-IN", "en-IN", mayura=True)


class FakeSarvam:
    def __init__(self):
        self.calls = []

    async def translate(self, text, src_code, dst_code, *, mayura):
        self.calls.append((src_code, dst_code, mayura))
        return f"[{dst_code}] {text}"


class FakeBhashini:
    def __init__(self):
        self.calls = []

    async def translate(self, text, src, dst):
        self.calls.append((src, dst))
        return f"[{dst}] {text}"


async def test_translator_routes_each_pair_to_the_right_engine():
    s, b = FakeSarvam(), FakeBhashini()
    t = Translator(registry(), s, b)
    assert await t.translate("hello", "en", "kn") == "[kn-IN] hello"
    assert await t.translate("x", "kn", "gu") == "[gu-IN] x"
    assert await t.translate("x", "bho", "en") == "[en] x"
    assert await t.translate("same", "hi", "hi") == "same"
    assert s.calls == [("en-IN", "kn-IN", True), ("kn-IN", "gu-IN", False)]
    assert b.calls == [("bho", "en")]


async def test_to_many_skips_failed_targets():
    class Flaky(FakeSarvam):
        async def translate(self, text, src_code, dst_code, *, mayura):
            if dst_code == "gu-IN":
                raise ProviderError("down")
            return await super().translate(text, src_code, dst_code, mayura=mayura)

    t = Translator(registry(), Flaky(), FakeBhashini())
    out = await t.to_many("hello", "en", {"en", "hi", "gu"})
    assert out == {"hi": "[hi-IN] hello"}


def test_placeholder_and_quoted_values(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SARVAM_API_KEY", "your-sarvam-key")
    monkeypatch.setenv("GEMINI_API_KEY", '"real-looking-key"')
    s = Settings()
    assert s.sarvam_api_key == "" and not s.sarvam_ready
    assert s.gemini_api_key == "real-looking-key"


def test_settings_start_with_no_keys(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # no .env here
    for var in ("SARVAM_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY", "BHASHINI_USER_ID"):
        monkeypatch.delenv(var, raising=False)
    s = Settings()
    assert s.status() == {"sarvam": False, "llm": False, "bhashini": False, "twilio": False}
    assert s.livekit_api_key == "devkey"
