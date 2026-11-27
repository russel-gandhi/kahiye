"""Bhashini (government language platform): the only provider with Bhojpuri ASR, translation and TTS.

Flow per their docs: a config call (cached) returns the compute URL, an auth header and a
serviceId per task; then compute calls do the work.
"""

from __future__ import annotations

import base64

import httpx

from . import KeyNotSet, ProviderError

CONFIG_URL = "https://meity-auth.ulcacontrib.org/ulca/apis/v0/model/getModelsPipeline"


class Bhashini:
    def __init__(self, user_id: str, api_key: str, pipeline_id: str, client: httpx.AsyncClient | None = None):
        self._ready = bool(user_id and api_key and pipeline_id)
        self._headers = {"userID": user_id, "ulcaApiKey": api_key}
        self._pipeline_id = pipeline_id
        self._http = client or httpx.AsyncClient(timeout=30)
        self._configs: dict[tuple, tuple[str, dict[str, str], str]] = {}

    async def _config(self, task: str, language: dict) -> tuple[str, dict[str, str], str]:
        """(compute url, auth header, serviceId) for one task, cached per language setup."""
        if not self._ready:
            raise KeyNotSet("Bhashini")
        key = (task, tuple(sorted(language.items())))
        if key in self._configs:
            return self._configs[key]
        body = {
            "pipelineTasks": [{"taskType": task, "config": {"language": language}}],
            "pipelineRequestConfig": {"pipelineId": self._pipeline_id},
        }
        try:
            r = await self._http.post(CONFIG_URL, json=body, headers=self._headers)
            if r.is_error:  # Bhashini explains failures in the body; keep it for the logs
                raise ProviderError(f"Bhashini config call failed for {task}: {r.status_code} {r.text[:300]}")
            data = r.json()
            endpoint = data["pipelineInferenceAPIEndPoint"]
            auth = endpoint["inferenceApiKey"]
            service_id = data["pipelineResponseConfig"][0]["config"][0]["serviceId"]
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
            raise ProviderError(f"Bhashini config call failed for {task}: {e}") from e
        result = (endpoint["callbackUrl"], {auth["name"]: auth["value"]}, service_id)
        self._configs[key] = result
        return result

    async def _compute(self, task: str, language: dict, extra: dict, input_data: dict) -> dict:
        url, auth, service_id = await self._config(task, language)
        body = {
            "pipelineTasks": [{"taskType": task, "config": {"language": language, "serviceId": service_id, **extra}}],
            "inputData": input_data,
        }
        try:
            r = await self._http.post(url, json=body, headers=auth)
            r.raise_for_status()
            return r.json()["pipelineResponse"][0]
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
            raise ProviderError(f"Bhashini {task} compute failed: {e}") from e

    async def transcribe(self, wav: bytes, lang: str, sample_rate: int = 16000) -> str:
        out = await self._compute(
            "asr",
            {"sourceLanguage": lang},
            {"audioFormat": "wav", "samplingRate": sample_rate},
            {"audio": [{"audioContent": base64.b64encode(wav).decode()}]},
        )
        try:
            return out["output"][0]["source"]
        except (KeyError, IndexError, TypeError) as e:
            raise ProviderError("Bhashini ASR returned no text") from e

    async def translate(self, text: str, src: str, dst: str) -> str:
        out = await self._compute(
            "translation",
            {"sourceLanguage": src, "targetLanguage": dst},
            {},
            {"input": [{"source": text}]},
        )
        try:
            return out["output"][0]["target"]
        except (KeyError, IndexError, TypeError) as e:
            raise ProviderError("Bhashini translation returned no text") from e

    async def speak(self, text: str, lang: str, gender: str = "female") -> bytes:
        """WAV bytes."""
        out = await self._compute(
            "tts",
            {"sourceLanguage": lang},
            {"gender": gender},
            {"input": [{"source": text}]},
        )
        try:
            return base64.b64decode(out["audio"][0]["audioContent"])
        except (KeyError, IndexError, TypeError, ValueError) as e:
            raise ProviderError("Bhashini TTS returned no audio") from e
