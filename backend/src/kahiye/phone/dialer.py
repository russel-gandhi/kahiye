"""Placing calls and checking that webhooks really come from Twilio."""

from __future__ import annotations

import asyncio
import re
import time
from collections import defaultdict
from typing import Protocol

from ..settings import Settings

E164 = re.compile(r"^\+[1-9]\d{7,14}$")


class Dialer(Protocol):
    async def call(self, to: str, twiml_url: str, status_url: str, time_limit: int) -> str: ...


class TwilioDialer:
    def __init__(self, s: Settings):
        from twilio.rest import Client

        self._client = Client(s.twilio_account_sid, s.twilio_auth_token)
        self._from = s.twilio_phone_number

    async def call(self, to: str, twiml_url: str, status_url: str, time_limit: int) -> str:
        call = await asyncio.to_thread(
            self._client.calls.create,
            to=to,
            from_=self._from,
            url=twiml_url,
            method="POST",
            status_callback=status_url,
            status_callback_method="POST",
            status_callback_event=["completed"],
            time_limit=time_limit,  # a hard stop enforced by Twilio, whatever our server does
        )
        return call.sid


def signature_ok(s: Settings, url: str, params: dict, signature: str) -> bool:
    if not s.twilio_validate_signatures:
        return True
    if not s.twilio_auth_token or not signature:
        return False
    from twilio.request_validator import RequestValidator

    return RequestValidator(s.twilio_auth_token).validate(url, params, signature)


class DailyLimit:
    """Caps demo calls per number and overall, per UTC day, so a public demo can't drain the credit."""

    def __init__(self, per_key: int, total: int):
        self.per_key, self.total = per_key, total
        self._day = ""
        self._counts: dict[str, int] = defaultdict(int)
        self._all = 0

    def allow(self, key: str, now: float | None = None) -> bool:
        day = time.strftime("%Y-%m-%d", time.gmtime(now if now is not None else time.time()))
        if day != self._day:
            self._day, self._counts, self._all = day, defaultdict(int), 0
        if self._all >= self.total or self._counts[key] >= self.per_key:
            return False
        self._counts[key] += 1
        self._all += 1
        return True
