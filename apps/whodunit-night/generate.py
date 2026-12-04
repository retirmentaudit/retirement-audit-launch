"""Skeleton first. A kit is shown only after our filter and, when wired, OpenAI moderation."""

from __future__ import annotations

from engine import Unsolvable, generate_skeleton
from moderate import kit_plain_text, moderate_kit
from model import Kit, PartyInput
from moderation_log import record_block
from prose import polish_opening, write_prose


def generate_kit(party: PartyInput, seed: int, client=None, moderator=None, safety_id: str | None = None) -> Kit:
    """Build a solvable kit and refuse it when a filter flags it.

    `moderator` is called with the kit text and the hashed id before the kit is
    returned. The hosted app passes OpenAI's Moderation API. Tests that only
    check the plot can omit it. A flagged kit is rebuilt from a new seed.
    """
    last: list[str] = []
    for attempt in range(4):
        skeleton, _report = generate_skeleton(party, seed + attempt * 17)
        kit = write_prose(party, skeleton, include_traits=attempt == 0)
        if client is not None and safety_id and attempt == 0:
            kit = polish_opening(client, kit, safety_id)
        reasons = moderate_kit(kit)
        if reasons:
            record_block(reasons)
            last = reasons
            continue
        if moderator is not None:
            flagged = list(moderator(kit_plain_text(kit), safety_id or ""))
            if flagged:
                record_block(flagged)
                last = flagged
                continue
        return kit
    raise Unsolvable(last or ["moderation"])
