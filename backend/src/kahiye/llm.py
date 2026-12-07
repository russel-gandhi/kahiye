"""The LLM behind Kahiye's brain, behind one tiny interface so the provider is a config switch.

- gemini (default): Google AI Studio key, free tier. Flash-Lite has far more free requests per
  day than Flash, so it's the default model.
- groq: free fallback for when the Gemini daily quota runs out (LLM_PROVIDER=groq).

Every call returns JSON text matching a schema, or "" on any failure: a missed call must never
break a live consultation.
"""

from __future__ import annotations

import asyncio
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

        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_json_schema=schema,
            temperature=0.2,
            max_output_tokens=max_tokens,
        )
        for attempt in (1, 2):
            try:
                response = await self._client.aio.models.generate_content(
                    model=self._model, contents=user, config=config
                )
                return response.text or ""
            except errors.APIError as e:
                code = getattr(e, "code", None)
                # 503 "high demand" is usually momentary: one quick retry. 429 = quota used up.
                log.warning("Gemini error %s (attempt %d)", code, attempt)
                if code in (500, 503) and attempt == 1:
                    await asyncio.sleep(0.6)
                    continue
                return ""
            except Exception as e:  # network errors surface as several types; never break the call
                log.warning("Gemini unreachable: %s", type(e).__name__)
                return ""
        return ""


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


class FallbackLLM:
    """The selected provider first; if it returns nothing (quota, outage), the other one."""

    def __init__(self, primary: LLM, secondary: LLM):
        self._primary, self._secondary = primary, secondary
        self.name = f"{primary.name}+{secondary.name}"

    async def complete_json(self, system: str, user: str, schema: dict, max_tokens: int) -> str:
        text = await self._primary.complete_json(system, user, schema, max_tokens)
        if text:
            return text
        log.info("%s returned nothing; trying %s", self._primary.name, self._secondary.name)
        return await self._secondary.complete_json(system, user, schema, max_tokens)


def make_llm(provider: str, gemini_key: str, gemini_model: str, groq_key: str, groq_model: str) -> LLM | None:
    """The configured LLM, or None when its key isn't set (features then show "key not set").
    When the other provider's key is also set, it becomes the automatic fallback."""
    if provider == "groq":
        if not groq_key:
            return None
        main = GroqLLM(groq_key, groq_model)
        return FallbackLLM(main, GeminiLLM(gemini_key, gemini_model)) if gemini_key else main
    if not gemini_key:
        return None
    main = GeminiLLM(gemini_key, gemini_model)
    return FallbackLLM(main, GroqLLM(groq_key, groq_model)) if groq_key else main
