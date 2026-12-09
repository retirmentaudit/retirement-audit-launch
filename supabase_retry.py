"""Retry Supabase calls that die at the edge before they reach the database.

Cloudflare 520-526 (and other 5xx) responses are transient and do not mean
the request was applied. A 4xx, including a bad login, is not retried.
Stripe calls do not belong here: creating a Checkout Session can charge the
card, so those stay outside this helper.
"""

from __future__ import annotations

import re
import time

FRIENDLY_UNAVAILABLE = "Our database was briefly unavailable. Please try again in a minute."
_GATEWAY_5XX = re.compile(r"\b5\d\d\b")
_ATTEMPTS = 3
_BACKOFF_SECONDS = (0.5, 1.0)


class TransientDatabaseError(Exception):
    """A gateway failure that is safe to show to a buyer."""


def is_gateway_error(error: BaseException | str) -> bool:
    """True for 5xx edge failures. 4xx and auth failures are false."""
    for attr in ("code", "status_code", "status"):
        code = getattr(error, attr, None)
        if isinstance(code, int) and 500 <= code <= 599:
            return True
    return _GATEWAY_5XX.search(str(error)) is not None


def looks_like_html(error: BaseException | str) -> bool:
    text = str(error).lower()
    return "<html" in text or "<!doctype" in text or "<head" in text or "<body" in text


def user_facing_error(error: BaseException | str) -> str:
    """Never return a Cloudflare page or other raw HTML."""
    if isinstance(error, TransientDatabaseError):
        return FRIENDLY_UNAVAILABLE
    if is_gateway_error(error) or looks_like_html(error):
        return FRIENDLY_UNAVAILABLE
    return str(error)


def call_with_retry(operation, *, sleep=time.sleep):
    """Run operation up to three times. Sleep 0.5s, then 1s, between 5xx failures."""
    last_error: BaseException | None = None
    for attempt in range(_ATTEMPTS):
        try:
            return operation()
        except TransientDatabaseError:
            raise
        except Exception as exc:
            last_error = exc
            if not is_gateway_error(exc) or attempt == _ATTEMPTS - 1:
                if is_gateway_error(exc) or looks_like_html(exc):
                    raise TransientDatabaseError(FRIENDLY_UNAVAILABLE) from exc
                raise
            sleep(_BACKOFF_SECONDS[attempt])
    raise TransientDatabaseError(FRIENDLY_UNAVAILABLE) from last_error


class _RetryingBuilder:
    def __init__(self, inner, sleep):
        self._inner = inner
        self._sleep = sleep

    def execute(self, *args, **kwargs):
        return call_with_retry(lambda: self._inner.execute(*args, **kwargs), sleep=self._sleep)

    def __getattr__(self, name):
        attr = getattr(self._inner, name)
        if not callable(attr):
            return attr

        def method(*args, **kwargs):
            result = attr(*args, **kwargs)
            if hasattr(result, "execute"):
                return _RetryingBuilder(result, self._sleep)
            return result

        return method


class _RetryingAuth:
    def __init__(self, auth, sleep):
        self._auth = auth
        self._sleep = sleep

    def __getattr__(self, name):
        attr = getattr(self._auth, name)
        if not callable(attr):
            return attr

        def method(*args, **kwargs):
            return call_with_retry(lambda: attr(*args, **kwargs), sleep=self._sleep)

        return method


class RetryingSupabase:
    """Supabase client whose requests retry gateway 5xx and hide raw HTML.

    Stripe is a different object. Do not pass it through this wrapper.
    """

    def __init__(self, client, sleep=time.sleep):
        self._client = client
        self._sleep = sleep

    def table(self, name):
        return _RetryingBuilder(self._client.table(name), self._sleep)

    def rpc(self, function, params=None):
        return _RetryingBuilder(self._client.rpc(function, params), self._sleep)

    @property
    def auth(self):
        return _RetryingAuth(self._client.auth, self._sleep)

    def __getattr__(self, name):
        return getattr(self._client, name)
