"""Skeleton first. Prose only after the checker passes."""

from __future__ import annotations

from engine import Unsolvable, generate_skeleton
from moderate import moderate_kit
from model import Kit, PartyInput
from prose import polish_opening, write_prose


def generate_kit(party: PartyInput, seed: int, client=None) -> Kit:
    skeleton, _report = generate_skeleton(party, seed)
    kit = write_prose(party, skeleton)
    if client is not None:
        kit = polish_opening(client, kit)
    reasons = moderate_kit(kit)
    if reasons:
        kit = write_prose(party, skeleton, include_traits=False)
        reasons = moderate_kit(kit)
        if reasons:
            raise Unsolvable(reasons)
    return kit
