"""In-process limits for signup and the correction form.

The buckets live in this process only. The database also caps correction
requests at RESPONSE_EMAIL_DAILY_LIMIT per email per day.
"""

from __future__ import annotations

import time

_HITS: dict[str, list[float]] = {}

SIGNUP_LIMIT = 5
SIGNUP_WINDOW_SECONDS = 60 * 60
RESPONSE_LIMIT = 5
RESPONSE_WINDOW_SECONDS = 60 * 60


def allow(bucket: str, limit: int, window_seconds: int, now: float | None = None) -> bool:
    moment = time.monotonic() if now is None else now
    recent = [stamp for stamp in _HITS.get(bucket, []) if moment - stamp < window_seconds]
    if len(recent) >= limit:
        _HITS[bucket] = recent
        return False
    recent.append(moment)
    _HITS[bucket] = recent
    return True


def reset() -> None:
    _HITS.clear()
