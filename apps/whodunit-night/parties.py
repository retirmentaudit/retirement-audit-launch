"""Sample parties used by the demo, the tests, and the saved sample kits."""

from __future__ import annotations

from model import GuestInput, PartyInput

ADULT_SEED = 11
TAMER_SEED = 29


def sample_party(tone: str = "tamer") -> tuple[PartyInput, int]:
    if tone == "tamer":
        guests = (
            GuestInput(1, "Alex", "25-34", "brings a crossword"),
            GuestInput(2, "Blair", "35-44", "always brings soup"),
            GuestInput(3, "Casey", "45-54", "names every dog"),
            GuestInput(4, "Drew", "18-24", "wears two scarves"),
            GuestInput(5, "Eden", "65+", "tells a story about a lake"),
        )
        party = PartyInput(
            theme_id="lodge",
            vibe="a snowed-in dinner with sharp, kind jokes",
            tone="tamer",
            guests=guests,
            host_attested=True,
            guests_attested=True,
            warning_acked=False,
        )
        return party, TAMER_SEED
    guests = (
        GuestInput(1, "Alex", "25-34", "always steals the aux cord"),
        GuestInput(2, "Blair", "35-44", "brings a flask to brunch"),
        GuestInput(3, "Casey", "25-34", "cannot whisper"),
        GuestInput(4, "Drew", "45-54", "flirts with the punch"),
        GuestInput(5, "Eden", "18-24", "collects hotel soaps"),
        GuestInput(6, "Frankie", "55-64", "narrates everyone's business"),
    )
    party = PartyInput(
        theme_id="harbor",
        vibe="a petty rich dinner where the toasts get a little too knowing",
        tone="adult",
        guests=guests,
        host_attested=True,
        guests_attested=True,
        warning_acked=True,
    )
    return party, ADULT_SEED
