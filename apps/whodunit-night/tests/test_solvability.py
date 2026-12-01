"""The checker is the product. These tests do not call a model."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from cast_bank import THEME_LIST
from engine import build_skeleton, check_solvability, repair_skeleton, validate_party
from generate import generate_kit
from model import GuestInput, PartyInput
from moderate import moderate_kit
from parties import sample_party
from prose import preview_public_text
from serialize import kit_from_dict, kit_to_dict

NAMES = ["Alex", "Blair", "Casey", "Drew", "Eden", "Frankie", "Gray", "Harper", "Indigo", "Jules", "Kai", "Lane"]
AGES = ["25-34", "35-44", "25-34", "45-54", "18-24", "55-64", "65+", "35-44", "25-34", "45-54", "18-24", "55-64"]


def party(tone="adult", n=6, theme="harbor", victim="npc", trait=""):
    guests = tuple(GuestInput(i + 1, NAMES[i], AGES[i], trait) for i in range(n))
    return PartyInput(
        theme_id=theme,
        vibe="a loud dinner",
        tone=tone,
        guests=guests,
        victim_mode=victim,
        victim_slot=1 if victim == "guest" else None,
        host_attested=True,
        guests_attested=True,
        warning_acked=tone == "adult",
    )


def test_generated_plots_have_one_culprit_across_sizes_and_tones():
    for tone in ("adult", "tamer"):
        for size in (4, 12):
            for theme in (THEME_LIST[0], THEME_LIST[-1]):
                for seed in (1, 11, 29):
                    kit = generate_kit(party(tone, size, theme.id), seed)
                    report = check_solvability(kit.skeleton)
                    assert report.ok, report.errors
                    assert report.remaining == (kit.skeleton.culprit_id,)
                    assert not moderate_kit(kit)


def test_guest_victim_is_not_a_suspect_and_the_plot_still_solves():
    kit = generate_kit(party(n=4, theme="river", victim="guest"), 5)
    report = check_solvability(kit.skeleton)
    assert report.ok, report.errors
    victim = next(c for c in kit.skeleton.characters if c.is_victim)
    assert victim.guest_name == "Alex"
    assert not victim.is_suspect
    assert kit.skeleton.culprit_id != victim.id


def test_dropping_an_alibi_leaves_two_suspects():
    skeleton = build_skeleton(party(), 11)
    alibi = next(clue for clue in skeleton.clues if clue.kind == "eliminates")
    broken = replace(skeleton, clues=tuple(clue for clue in skeleton.clues if clue.id != alibi.id))
    report = check_solvability(broken)
    assert not report.ok
    assert any(error.startswith("not_eliminated") or error.startswith("remaining") for error in report.errors)


def test_clearing_the_culprit_is_a_contradiction_and_repair_puts_them_back():
    skeleton = build_skeleton(party(), 11)
    first = next(clue for clue in skeleton.clues if clue.kind == "eliminates")
    broken = replace(
        skeleton,
        clues=tuple(
            replace(clue, rules_out=clue.rules_out + (skeleton.culprit_id,)) if clue.id == first.id else clue
            for clue in skeleton.clues
        ),
    )
    assert any(error.startswith("culprit_eliminated") for error in check_solvability(broken).errors)
    fixed = repair_skeleton(broken)
    report = check_solvability(fixed)
    assert report.ok, report.errors
    assert fixed.culprit_id == skeleton.culprit_id


def test_a_red_herring_that_names_the_culprit_fails():
    skeleton = build_skeleton(party(), 11)
    herring = next(clue for clue in skeleton.clues if clue.kind == "red_herring")
    broken = replace(
        skeleton,
        clues=tuple(
            replace(clue, points_at=skeleton.culprit_id) if clue.id == herring.id else clue
            for clue in skeleton.clues
        ),
    )
    assert any(error.startswith("herring_is_culprit") for error in check_solvability(broken).errors)


def test_support_clue_cannot_point_at_someone_who_is_cleared():
    skeleton = build_skeleton(party(), 11)
    innocent = next(clue.rules_out[0] for clue in skeleton.clues if clue.kind == "eliminates")
    means = next(clue for clue in skeleton.clues if clue.dimension == "means")
    broken = replace(
        skeleton,
        clues=tuple(replace(clue, points_at=innocent) if clue.id == means.id else clue for clue in skeleton.clues),
    )
    assert any(error.startswith("support_target") for error in check_solvability(broken).errors)


def test_preview_hides_the_solution_and_the_packets_keep_the_facts():
    kit = generate_kit(party(), 11)
    preview = preview_public_text(kit)
    assert "You did it" not in preview
    assert kit.disclaimer in preview
    packet_text = "\n".join(note for packet in kit.packets for _n, notes in packet.rounds for note in notes)
    for clue in kit.skeleton.clues:
        if clue.kind == "color":
            continue
        assert clue.fact not in preview
        assert clue.fact in packet_text or clue.fact in kit.reveal_script
    for guest in kit.party.guests:
        assert guest.age_range not in preview
        assert f"{guest.name} killed" not in kit.reveal_script
        assert f"{guest.name} robbed" not in "\n".join(sheet.secret for sheet in kit.sheets)


def test_roundtrip_keeps_the_solution():
    kit = generate_kit(party(tone="tamer", theme="lodge", n=5), 29)
    again = kit_from_dict(kit_to_dict(kit))
    assert check_solvability(again.skeleton).ok
    assert again.opening == kit.opening
    assert again.solution_steps == kit.solution_steps


def test_under_18_office_and_trademark_inputs_are_rejected():
    base = party()
    child = replace(base, guests=(replace(base.guests[0], age_range="13-17"),) + base.guests[1:])
    assert any("under 18" in error for error in validate_party(child))
    with pytest.raises(ValueError, match="under 18"):
        generate_kit(child, 1)
    assert validate_party(replace(base, tone="family"))
    assert validate_party(replace(base, vibe="an office edition"))
    assert validate_party(replace(base, vibe="in the style of Agatha Christie"))
    assert validate_party(replace(base, host_attested=False))
    assert validate_party(replace(base, warning_acked=False))
    tamer = party(tone="tamer")
    assert validate_party(replace(tamer, guests=(replace(tamer.guests[0], trait="totally nude"),) + tamer.guests[1:]))


def test_saved_sample_kits_pass_the_checker():
    folder = Path(__file__).resolve().parents[1] / "samples"
    for name in ("pg13.json", "cheeky.json"):
        payload = json.loads((folder / name).read_text(encoding="utf-8"))
        kit = kit_from_dict(payload["kit"])
        report = check_solvability(kit.skeleton)
        assert report.ok, report.errors
        assert payload["summary"]["solvability_ok"] is True
        assert payload["summary"]["culprit_role"]
        assert not moderate_kit(kit)
        assert "You did it" not in payload["summary"]["preview"]


def test_sample_parties_pass():
    for tone in ("adult", "tamer"):
        sample, seed = sample_party(tone)
        kit = generate_kit(sample, seed)
        assert check_solvability(kit.skeleton).ok
        assert not moderate_kit(kit)
        if tone == "adult":
            assert "too knowing" in kit.opening.lower()
        else:
            assert "too knowing" not in kit.opening.lower()


@pytest.mark.parametrize("theme", THEME_LIST)
def test_every_theme_has_twelve_original_roles(theme):
    assert len(theme.roles) == 12
    assert len({role.name for role in theme.roles}) == 12
    joined = " ".join(role.name for role in theme.roles).lower()
    for banned in ("cluedo", "sherlock", "poirot", "christie"):
        assert banned not in joined
        assert banned not in theme.opening_adult.lower()
        assert banned not in theme.opening_tamer.lower()
