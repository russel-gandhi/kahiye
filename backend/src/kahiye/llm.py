"""The LLM behind Kahiye's brain, behind one tiny interface so the provider is a config switch.

- gemini (default): Google AI Studio key, free tier. Flash-Lite has far more free requests per
  day than Flash, so it's the default model.
- groq: free fallback for when the Gemini daily quota runs out (LLM_PROVIDER=groq).

Every call returns JSON text matching a schema, or "" on any failure: a missed call must never
break a live consultation.
"""

from __future__ import annotations

import json
import logging
from typing import Protocol

log = logging.getLogger("kahiye.llm")


class LLM(Protocol):
    name: str

    async def complete_json(self, system: str, user: str, schema: dict, max_tokens: int) -> str: ...


class GeminiLLM:
    name = "gemini"

    def __init__(self, api_key: str, model: str):
        from google import genai

        self._client = genai.Client(api_key=api_key)
        self._model = model

    async def complete_json(self, system: str, user: str, schema: dict, max_tokens: int) -> str:
        from google.genai import errors, types

        try:
            response = await self._client.aio.models.generate_content(
                model=self._model,
                contents=user,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    response_mime_type="application/json",
                    response_json_schema=schema,
                    temperature=0.2,
                    max_output_tokens=max_tokens,
                ),
            )
        except errors.APIError as e:
            # 429 = free-tier quota used up; switch LLM_PROVIDER=groq to keep going.
            log.warning("Gemini error %s: %s", getattr(e, "code", "?"), str(e)[:200])
            return ""
        except Exception as e:  # network errors surface as several types; never break the call
            log.warning("Gemini unreachable: %s", e)
            return ""
        return response.text or ""


class GroqLLM:
    name = "groq"

    def __init__(self, api_key: str, model: str):
        from groq import AsyncGroq

        self._client = AsyncGroq(api_key=api_key)
        self._model = model

    async def complete_json(self, system: str, user: str, schema: dict, max_tokens: int) -> str:
        import groq

        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=[
                    # Schema repeated in the prompt: some Groq models follow it only best-effort.
                    {"role": "system", "content": f"{system}\n\nReply with JSON matching:\n{json.dumps(schema)}"},
                    {"role": "user", "content": user},
                ],
                response_format={
                    "type": "json_schema",
                    "json_schema": {"name": "kahiye", "schema": schema, "strict": True},
                },
                temperature=0.2,
                max_completion_tokens=max_tokens,
            )
        except groq.APIStatusError as e:
            log.warning("Groq error %s", e.status_code)
            return ""
        except groq.APIConnectionError as e:
            log.warning("Groq unreachable: %s", e)
            return ""
        return response.choices[0].message.content or ""


def make_llm(provider: str, gemini_key: str, gemini_model: str, groq_key: str, groq_model: str) -> LLM | None:
    """The configured LLM, or None when its key isn't set (features then show "key not set")."""
    if provider == "groq":
        return GroqLLM(groq_key, groq_model) if groq_key else None
    return GeminiLLM(gemini_key, gemini_model) if gemini_key else None
