"""Sarvam text translation: Mayura (colloquial, English <-> Indian) and sarvam-translate (formal,
any pair of the 22 scheduled languages)."""

from __future__ import annotations

from sarvamai import AsyncSarvamAI
from sarvamai.core.api_error import ApiError

from . import KeyNotSet, ProviderError

MAYURA_CHAR_LIMIT = 1000
SARVAM_TRANSLATE_CHAR_LIMIT = 2000


class SarvamText:
    def __init__(self, api_key: str):
        self._client = AsyncSarvamAI(api_subscription_key=api_key) if api_key else None

    async def translate(self, text: str, src_code: str, dst_code: str, *, mayura: bool) -> str:
        if self._client is None:
            raise KeyNotSet("Sarvam")
        limit = MAYURA_CHAR_LIMIT if mayura else SARVAM_TRANSLATE_CHAR_LIMIT
        try:
            response = await self._client.text.translate(
                input=text[:limit],
                source_language_code=src_code,
                target_language_code=dst_code,
                model="mayura:v1" if mayura else "sarvam-translate:v1",
                # Colloquial reads like a person talking; sarvam-translate only supports formal.
                mode="modern-colloquial" if mayura else "formal",
            )
        except ApiError as e:
            raise ProviderError(f"Sarvam translate failed ({e.status_code}): {str(e.body)[:300]}") from e
        return response.translated_text

    async def speak(self, text: str, lang_code: str) -> bytes:
        """WAV bytes from Bulbul v4 flash."""
        if self._client is None:
            raise KeyNotSet("Sarvam")
        try:
            response = await self._client.text_to_speech.convert(
                text=text[:2500], language_code=lang_code, model="bulbul:v4-flash", output_audio_codec="wav"
            )
        except ApiError as e:
            raise ProviderError(f"Sarvam TTS failed ({e.status_code})") from e
        if not response.audios:
            raise ProviderError("Sarvam TTS returned no audio")
        import base64

        return base64.b64decode(response.audios[0])
