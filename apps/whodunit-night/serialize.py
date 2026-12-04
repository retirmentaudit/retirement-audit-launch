"""JSON-friendly kit records. Tuples come back as tuples."""

from __future__ import annotations

from dataclasses import asdict

from model import (
    Beat,
    Character,
    Clue,
    GuestInput,
    Kit,
    Packet,
    PartyInput,
    Sheet,
    Skeleton,
)


def _party(data: dict) -> PartyInput:
    return PartyInput(
        theme_id=data["theme_id"],
        vibe=data.get("vibe") or "",
        tone=data["tone"],
        guests=tuple(GuestInput(**guest) for guest in data["guests"]),
        victim_mode=data.get("victim_mode") or "npc",
        victim_slot=data.get("victim_slot"),
        host_attested=bool(data.get("host_attested")),
        guests_attested=bool(data.get("guests_attested")),
        warning_acked=bool(data.get("warning_acked")),
    )


def _character(data: dict) -> Character:
    return Character(**data)


def _clue(data: dict) -> Clue:
    payload = dict(data)
    payload["rules_out"] = tuple(payload.get("rules_out") or ())
    return Clue(**payload)


def _sheet(data: dict) -> Sheet:
    return Sheet(**data)


def _packet(data: dict) -> Packet:
    rounds = tuple((int(number), tuple(lines)) for number, lines in data["rounds"])
    payload = dict(data)
    payload["rounds"] = rounds
    return Packet(**payload)


def _skeleton(data: dict) -> Skeleton:
    return Skeleton(
        seed=int(data["seed"]),
        theme_id=data["theme_id"],
        theme_title=data["theme_title"],
        tone=data["tone"],
        victim_id=data["victim_id"],
        culprit_id=data["culprit_id"],
        motive=data["motive"],
        means=data["means"],
        opportunity=data["opportunity"],
        window=(int(data["window"][0]), int(data["window"][1])),
        scene=data["scene"],
        alibi_place=data["alibi_place"],
        alibi_keeper=data["alibi_keeper"],
        characters=tuple(_character(row) for row in data["characters"]),
        clues=tuple(_clue(row) for row in data["clues"]),
        timeline=tuple(Beat(**row) for row in data["timeline"]),
    )


def kit_to_dict(kit: Kit) -> dict:
    return asdict(kit)


def kit_from_dict(data: dict) -> Kit:
    return Kit(
        party=_party(data["party"]),
        skeleton=_skeleton(data["skeleton"]),
        opening=data["opening"],
        sheets=tuple(_sheet(row) for row in data["sheets"]),
        packets=tuple(_packet(row) for row in data["packets"]),
        host_sections=tuple((title, body) for title, body in data["host_sections"]),
        reveal_script=data["reveal_script"],
        solution_steps=tuple(data["solution_steps"]),
        disclaimer=data["disclaimer"],
        ai_label=data["ai_label"],
        prose_source=data.get("prose_source") or "template",
        seed=int(data["seed"]),
    )


def party_to_dict(party: PartyInput) -> dict:
    return asdict(party)
