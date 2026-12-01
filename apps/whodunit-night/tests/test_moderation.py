"""Content filters, the block log, and the OpenAI moderation seam. No network."""

from types import SimpleNamespace

import pytest

from engine import validate_party
from generate import generate_kit
from model import DEFAULT_TONE
from moderate import moderate_text
from moderation_log import block_counts, recent_blocks, reset_blocks
from openai_guard import PROMPT_RULES, classify_text, safety_identifier
from parties import sample_party


def test_pg13_is_the_default_and_cheeky_still_needs_the_warning():
    assert DEFAULT_TONE == "tamer"
    party, _seed = sample_party()
    assert party.tone == "tamer"
    cheeky, _seed = sample_party("adult")
    assert cheeky.warning_acked is True
    blocked = validate_party(type(cheeky)(**{**cheeky.__dict__, "warning_acked": False}))
    assert any("content warning" in error for error in blocked)


def test_under_18_is_refused_before_a_plot_is_built():
    party, _seed = sample_party()
    guests = (type(party.guests[0])(party.guests[0].slot, party.guests[0].name, "12-17", ""),) + party.guests[1:]
    under = type(party)(**{**party.__dict__, "guests": guests})
    with pytest.raises(ValueError, match="under 18"):
        generate_kit(under, 3)


def test_filters_block_explicit_text_minors_and_attacks_on_named_guests():
    names = ["Alex"]
    assert "explicit" in moderate_text("a nude scene", "adult", names)
    assert "explicit" in moderate_text("a nude scene", "tamer", names)
    assert "minor" in moderate_text("the teenager slipped out", "tamer", names)
    assert "sexual_about_guest" in moderate_text("Alex was sleeping with the host", "adult", names)
    assert "presented_as_fact" in moderate_text("Alex actually killed the host", "adult", names)
    assert "harassment" in moderate_text("Alex is an idiot", "tamer", names)
    assert "protected_trait" in moderate_text("Alex is gay and that is why", "adult", names)
    assert moderate_text("Alex is playing Captain Ness. The character shared one glass.", "adult", names) == []


def test_block_log_keeps_reason_codes_and_drops_guest_data():
    reset_blocks()
    from moderation_log import record_block

    record_block(["explicit", "minor"])
    record_block(["Alex actually killed someone"])
    assert recent_blocks()[0] == ("explicit", "minor")
    assert recent_blocks()[1] == ("redacted",)
    assert "Alex" not in str(recent_blocks())
    assert block_counts()["explicit"] == 1
    reset_blocks()


def test_openai_moderation_flags_block_the_kit_and_a_clean_result_does_not():
    reset_blocks()

    class _Client:
        def __init__(self, flagged):
            self.flagged = flagged
            self.calls = []
            self.moderations = self

        def create(self, **kwargs):
            self.calls.append(kwargs)
            categories = SimpleNamespace(sexual=self.flagged, harassment=False)
            return SimpleNamespace(results=[SimpleNamespace(flagged=self.flagged, categories=categories)])

    dirty = _Client(True)
    safety = safety_identifier("user-1")
    assert safety != "user-1"
    assert "@" not in safety
    reasons = classify_text(dirty, "kit text", safety)
    assert reasons == ["openai:sexual"]
    assert dirty.calls[0]["model"] == "omni-moderation-latest"
    assert dirty.calls[0]["extra_headers"]["OpenAI-Safety-Identifier"] == safety

    party, seed = sample_party("tamer")
    with pytest.raises(Exception, match="openai:sexual"):
        generate_kit(party, seed, moderator=lambda _text, _sid: ["openai:sexual"], safety_id=safety)
    assert "openai:sexual" in block_counts()

    clean = generate_kit(party, seed, moderator=lambda _text, _sid: [], safety_id=safety)
    assert clean.skeleton.tone == "tamer"
    assert "bypass" not in PROMPT_RULES.lower()
    assert "under 18" in PROMPT_RULES
    reset_blocks()
