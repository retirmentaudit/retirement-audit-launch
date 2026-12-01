"""Counts of blocked kits. Reason codes only. No guest names and no kit text."""

from __future__ import annotations

import logging
import re

_log = logging.getLogger("whodunit.moderation")
_CODE = re.compile(r"^[a-z0-9_.:/-]+$")
_events: list[tuple[str, ...]] = []


def reset_blocks() -> None:
    _events.clear()


def record_block(reasons: list[str]) -> None:
    safe = tuple(reason if _CODE.fullmatch(reason or "") else "redacted" for reason in reasons)
    if not safe:
        return
    _events.append(safe)
    _log.info("moderation_block count=%s reasons=%s", len(safe), ",".join(safe))


def recent_blocks() -> list[tuple[str, ...]]:
    return list(_events)


def block_counts() -> dict[str, int]:
    counts: dict[str, int] = {}
    for event in _events:
        for reason in event:
            counts[reason] = counts.get(reason, 0) + 1
    return counts
