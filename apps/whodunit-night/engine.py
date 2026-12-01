"""Build a mystery skeleton, then prove it has one solution.

Prose is a later step. This module only deals with the plot structure.
"""

from __future__ import annotations

import re
from dataclasses import replace
from random import Random

from cast_bank import THEMES, Theme
from model import (
    ALIBI_AT,
    ENTER_AT,
    FOUND_AT,
    HERRING_AT,
    KEY_AT,
    LEAVE_AT,
    WINDOW_END,
    WINDOW_START,
    Beat,
    Character,
    Clue,
    GuestInput,
    PartyInput,
    Skeleton,
    SolveReport,
    clock_label,
)

BLOCKED_INPUT = re.compile(
    r"\b(cluedo|agatha christie|sherlock holmes|orient express|knives out|"
    r"only murders in the building|in the style of|office edition|workplace)\b",
    re.I,
)
CONTACT_INPUT = re.compile(
    r"(@|\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b|https?://|www\.|"
    r"\b(high school|elementary|middle school|university|college)\b)",
    re.I,
)
MINOR_INPUT = re.compile(
    r"\b(child\s*porn|underage|preteen|lolita)\b|"
    r"\b(child|children|kid|kids|minor|teen|teenager)\b.{0,30}\b(sex|sexual|nude|porn)\b",
    re.I,
)
TRUE_STORY = re.compile(r"\b(true story|really happened|actually happened)\b", re.I)


class Unsolvable(RuntimeError):
    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors) or "unsolvable")
        self.errors = errors


def _inside(minutes: int | None) -> bool:
    return minutes is not None and WINDOW_START <= minutes <= WINDOW_END


def validate_party(party: PartyInput) -> list[str]:
    errors: list[str] = []
    if not party.host_attested:
        errors.append("Confirm you are 18 or older.")
    if not party.guests_attested:
        errors.append("Confirm every guest is 18 or older and that you have their OK.")
    if party.tone not in ("adult", "tamer"):
        errors.append("Pick PG-13 or cheeky party humor.")
    elif party.tone == "adult" and not party.warning_acked:
        errors.append("Acknowledge the content warning to use cheeky party humor.")
    if party.theme_id not in THEMES:
        errors.append("Pick a setting from the list.")
    if party.victim_mode not in ("npc", "guest"):
        errors.append("The victim is either a fictional host or one guest's character.")
    guests = list(party.guests)
    if not 4 <= len(guests) <= 12:
        errors.append("Use 4 to 12 guests.")
    seen = set()
    slots = set()
    for guest in guests:
        if guest.slot in slots:
            errors.append("Each guest needs their own row.")
        slots.add(guest.slot)
        name = (guest.name or "").strip()
        if not name or len(name) > 24 or not re.fullmatch(r"[A-Za-z][A-Za-z .'\-]{0,23}", name):
            errors.append(f"Use a first name or nickname for guest {guest.slot}.")
        elif len(name.split()) > 3:
            errors.append(f"Keep {name} to a first name or nickname.")
        key = name.lower()
        if key and key in seen:
            errors.append(f"{name} is listed twice. Use a nickname so the booklets stay distinct.")
        seen.add(key)
        if guest.age_range not in ("18-24", "25-34", "35-44", "45-54", "55-64", "65+"):
            errors.append("This party is 18+ only. A guest under 18 cannot be included.")
        blob = f"{guest.trait or ''}"
        if CONTACT_INPUT.search(name) or CONTACT_INPUT.search(blob):
            errors.append("Leave out phone numbers, emails, links, and schools.")
        if MINOR_INPUT.search(blob) or MINOR_INPUT.search(party.vibe or "") or _minor_mention(blob) or _minor_mention(party.vibe or ""):
            errors.append("This party is 18+ only. Nothing in it can involve anyone under 18.")
    if party.victim_mode == "guest" and party.victim_slot not in slots:
        errors.append("Choose which guest's character is the victim.")
    vibe = party.vibe or ""
    if BLOCKED_INPUT.search(vibe) or BLOCKED_INPUT.search(" ".join(g.trait or "" for g in guests)):
        errors.append("Pick an original setting. We don't use trademarked mystery brands or a workplace edition.")
    if TRUE_STORY.search(vibe):
        errors.append("Tell us a fictional vibe, not a true story.")
    from moderate import EXPLICIT, TAMER_BLOCK

    joined = " ".join([vibe, *(g.trait or "" for g in guests)])
    if EXPLICIT.search(joined):
        errors.append("Keep jokes to cheeky innuendo. No explicit sexual content, nudity, or fetish material.")
    if party.tone == "tamer" and TAMER_BLOCK.search(joined):
        errors.append("That joke is too sharp for PG-13. Switch to cheeky party humor or soften it.")
    return errors


def _minor_mention(text: str) -> bool:
    from moderate import MINOR_REFERENCE

    return bool(text and MINOR_REFERENCE.search(text))


def _by_id(skeleton: Skeleton) -> dict[str, Character]:
    return {character.id: character for character in skeleton.characters}


def check_solvability(skeleton: Skeleton) -> SolveReport:
    """Every innocent can be cleared, and the clues leave exactly the culprit."""
    errors: list[str] = []
    characters = _by_id(skeleton)
    suspects = [c for c in skeleton.characters if c.is_suspect]
    suspect_ids = {c.id for c in suspects}
    culprit = characters.get(skeleton.culprit_id)
    victim = characters.get(skeleton.victim_id)

    if victim is None or not victim.is_victim:
        errors.append("victim_missing")
    if culprit is None or not culprit.is_suspect or culprit.is_victim:
        errors.append("culprit_not_suspect")
    if skeleton.victim_id == skeleton.culprit_id:
        errors.append("culprit_is_victim")
    if skeleton.window != (WINDOW_START, WINDOW_END):
        errors.append("window")
    if not skeleton.motive or not skeleton.means or not skeleton.opportunity:
        errors.append("means_motive_opportunity")

    ids = [clue.id for clue in skeleton.clues]
    if len(ids) != len(set(ids)):
        errors.append("duplicate_clue_id")

    eliminated: set[str] = set()
    support_dims: list[str] = []
    herrings = []
    for clue in skeleton.clues:
        if clue.round not in (1, 2, 3):
            errors.append(f"bad_round:{clue.id}")
        if clue.holder not in suspect_ids:
            errors.append(f"bad_holder:{clue.id}")
        if clue.points_at and clue.points_at in clue.rules_out:
            errors.append(f"self_contradiction:{clue.id}")
        for person_id in clue.rules_out:
            if person_id == skeleton.culprit_id:
                errors.append(f"culprit_eliminated:{clue.id}")
            if person_id == skeleton.victim_id:
                errors.append(f"victim_eliminated:{clue.id}")
            if person_id not in suspect_ids:
                errors.append(f"rules_out_unknown:{clue.id}")
        if clue.kind == "eliminates":
            if len(clue.rules_out) != 1:
                errors.append(f"empty_elimination:{clue.id}")
            if clue.where != "alibi" or not clue.source_is_npc or not _inside(clue.when_minutes):
                errors.append(f"weak_alibi:{clue.id}")
            eliminated.update(clue.rules_out)
        elif clue.kind == "supports":
            if clue.rules_out:
                errors.append(f"support_eliminates:{clue.id}")
            if clue.points_at != skeleton.culprit_id:
                errors.append(f"support_target:{clue.id}")
            if not clue.source_is_npc:
                errors.append(f"support_not_independent:{clue.id}")
            support_dims.append(clue.dimension)
            if clue.dimension == "opportunity" and (clue.where != "scene" or not _inside(clue.when_minutes)):
                errors.append(f"opportunity_window:{clue.id}")
        elif clue.kind == "red_herring":
            if clue.rules_out or clue.points_at is None:
                errors.append(f"bad_herring:{clue.id}")
            if clue.points_at == skeleton.culprit_id:
                errors.append(f"herring_is_culprit:{clue.id}")
            if clue.when_minutes is None or clue.when_minutes >= WINDOW_START or clue.where != "before":
                errors.append(f"herring_timing:{clue.id}")
            herrings.append(clue)
        elif clue.kind == "color":
            if clue.rules_out or clue.points_at:
                errors.append(f"color_has_logic:{clue.id}")
        else:
            errors.append(f"bad_kind:{clue.id}")

    for needed in ("means", "opportunity", "motive"):
        if support_dims.count(needed) != 1:
            errors.append(f"support_missing:{needed}")

    remaining = tuple(sorted(suspect_ids - eliminated))
    if culprit is not None and remaining != (skeleton.culprit_id,):
        errors.append("remaining:" + ",".join(remaining))

    cleared = {person for clue in skeleton.clues if clue.kind == "eliminates" for person in clue.rules_out}
    for suspect in suspects:
        if suspect.id == skeleton.culprit_id:
            if suspect.id in cleared:
                errors.append("culprit_has_alibi")
            continue
        if suspect.id not in cleared:
            errors.append(f"not_eliminated:{suspect.id}")

    needed_herrings = 1 if len(suspects) <= 2 else 2
    if len(herrings) < needed_herrings:
        errors.append("herring_missing")
    for herring in herrings:
        if not any(herring.points_at in clue.rules_out and clue.id != herring.id for clue in skeleton.clues):
            errors.append(f"herring_not_cleared:{herring.id}")

    for beat in skeleton.timeline:
        actor = characters.get(beat.actor_id or "")
        if beat.where == "scene" and _inside(beat.clock_minutes) and actor and actor.is_suspect and actor.id != skeleton.culprit_id:
            errors.append(f"scene_conflict:{actor.id}")
        if beat.where == "alibi" and actor and actor.id == skeleton.culprit_id and _inside(beat.clock_minutes):
            errors.append("culprit_alibi_beat")
    for suspect in suspects:
        if suspect.id == skeleton.culprit_id:
            if not any(b.actor_id == suspect.id and b.where == "scene" and _inside(b.clock_minutes) for b in skeleton.timeline):
                errors.append("culprit_not_at_scene")
        elif not any(b.actor_id == suspect.id and b.where == "alibi" and _inside(b.clock_minutes) for b in skeleton.timeline):
            errors.append(f"alibi_beat_missing:{suspect.id}")

    return SolveReport(
        ok=not errors,
        errors=tuple(errors),
        remaining=remaining,
        eliminated=tuple(sorted(eliminated)),
    )


def _fact_alibi(theme: Theme, role: str) -> str:
    start, end = clock_label(WINDOW_START), clock_label(WINDOW_END)
    return (
        f"{role} is in the {theme.alibi_place} book at {clock_label(ALIBI_AT)}. "
        f"{theme.alibi_keeper}, who is not a guest, signed the book. "
        f"That is inside the window, from {start} to {end}. It clears {role}."
    )


def _fact_herring(theme: Theme, role: str) -> str:
    return (
        f"A {theme.herring_object} marked for {role} was in the {theme.scene}. "
        f"It was left at {clock_label(HERRING_AT)}, before the window, during a delivery the "
        f"{theme.alibi_keeper} noted. It does not put {role} in the {theme.scene} during the window."
    )


def _fact_means(theme: Theme, role: str, means: str) -> str:
    return (
        f"The means was {means}. The tag is signed out to {role}. "
        f"{theme.alibi_keeper}, who is not a guest, logged it from {clock_label(KEY_AT)} "
        f"to {clock_label(LEAVE_AT)}. No other guest is on that tag."
    )


def _fact_opportunity(theme: Theme, role: str) -> str:
    return (
        f"The automatic camera at the {theme.scene}, which is not a guest, shows {role} entering at "
        f"{clock_label(ENTER_AT)} and leaving at {clock_label(LEAVE_AT)}. "
        f"No other suspect is in that doorway between {clock_label(WINDOW_START)} and {clock_label(WINDOW_END)}."
    )


def _fact_motive(theme: Theme, role: str, motive: str) -> str:
    return (
        f"{motive}. The draft is a document in the {theme.scene}, not a guest's word. "
        f"It names {role} and nobody else at the table."
    )


def _holder(suspect_ids: list[str], index: int, avoid: str) -> str:
    for shift in range(len(suspect_ids)):
        candidate = suspect_ids[(index + 1 + shift) % len(suspect_ids)]
        if candidate != avoid:
            return candidate
    return suspect_ids[0]


def _clues_for(theme: Theme, characters: tuple[Character, ...], culprit_id: str, seed: int, tone: str) -> tuple[tuple[Clue, ...], tuple[Beat, ...]]:
    rng = Random(seed)
    suspects = [c for c in characters if c.is_suspect]
    suspect_ids = [c.id for c in suspects]
    innocents = [c for c in suspects if c.id != culprit_id]
    herring_count = 1 if len(innocents) < 2 else 2
    herring_targets = rng.sample(innocents, k=herring_count)
    herring_ids = {c.id for c in herring_targets}
    others = [c for c in innocents if c.id not in herring_ids]
    rounds: dict[str, int] = {}
    for index, person in enumerate(others):
        rounds[person.id] = 1 if index % 2 == 0 else 2
    if others and 1 not in rounds.values():
        rounds[others[0].id] = 1
    for person_id in herring_ids:
        rounds[person_id] = 3

    culprit = next(c for c in suspects if c.id == culprit_id)
    means = theme.means_adult if tone == "adult" else theme.means_tamer
    motive = (theme.motive_adult if tone == "adult" else theme.motive_tamer).format(
        role=culprit.role_name, victim=theme.victim_name
    )
    victim = next(character for character in characters if character.is_victim)
    clues: list[Clue] = []
    beats: list[Beat] = [
        Beat(HERRING_AT, "before", None, f"A delivery reached the {theme.scene} at {clock_label(HERRING_AT)}."),
        Beat(KEY_AT, "paper", culprit_id, f"The means tag left with {culprit.role_name} at {clock_label(KEY_AT)}."),
        Beat(ENTER_AT, "scene", culprit_id, f"{culprit.role_name} entered the {theme.scene} at {clock_label(ENTER_AT)}."),
        Beat(LEAVE_AT, "scene", culprit_id, f"{culprit.role_name} left the {theme.scene} at {clock_label(LEAVE_AT)}."),
        Beat(FOUND_AT, "scene", victim.id, f"{theme.victim_name} was found at {clock_label(FOUND_AT)} and would not wake up."),
    ]

    for index, person in enumerate(innocents):
        clues.append(
            Clue(
                id=f"alibi-{person.id}",
                round=rounds[person.id],
                kind="eliminates",
                dimension="alibi",
                rules_out=(person.id,),
                points_at=None,
                holder=_holder(suspect_ids, index, person.id),
                when_minutes=ALIBI_AT,
                where="alibi",
                source_is_npc=True,
                fact=_fact_alibi(theme, person.role_name),
            )
        )
        beats.append(
            Beat(ALIBI_AT, "alibi", person.id, f"{person.role_name} is in the {theme.alibi_place} book at {clock_label(ALIBI_AT)}.")
        )

    for index, person in enumerate(herring_targets):
        clues.append(
            Clue(
                id=f"herring-{person.id}",
                round=1,
                kind="red_herring",
                dimension="object",
                rules_out=(),
                points_at=person.id,
                holder=_holder(suspect_ids, index + 3, person.id),
                when_minutes=HERRING_AT,
                where="before",
                source_is_npc=True,
                fact=_fact_herring(theme, person.role_name),
            )
        )

    support_plan = (
        ("means", 2, "paper", KEY_AT, _fact_means(theme, culprit.role_name, means)),
        ("opportunity", 3, "scene", ENTER_AT, _fact_opportunity(theme, culprit.role_name)),
        ("motive", 3, "paper", None, _fact_motive(theme, culprit.role_name, motive)),
    )
    for offset, (dimension, round_no, where, when, fact) in enumerate(support_plan):
        clues.append(
            Clue(
                id=f"support-{dimension}",
                round=round_no,
                kind="supports",
                dimension=dimension,
                rules_out=(),
                points_at=culprit_id,
                holder=_holder(suspect_ids, offset, culprit_id),
                when_minutes=when,
                where=where,
                source_is_npc=True,
                fact=fact,
            )
        )

    held = {(clue.holder, clue.round) for clue in clues}
    color_i = 0
    for suspect in suspects:
        for round_no in (1, 2, 3):
            if (suspect.id, round_no) in held:
                continue
            color_i += 1
            clues.append(
                Clue(
                    id=f"color-{suspect.id}-{round_no}",
                    round=round_no,
                    kind="color",
                    dimension="color",
                    rules_out=(),
                    points_at=None,
                    holder=suspect.id,
                    when_minutes=None,
                    where="none",
                    source_is_npc=False,
                    fact=(
                        f"You notice nothing that moves the window. The room is loud. "
                        f"This card does not clear or accuse {suspect.role_name} or anyone else."
                    ),
                )
            )
    return tuple(clues), tuple(beats)


def build_skeleton(party: PartyInput, seed: int) -> Skeleton:
    theme = THEMES[party.theme_id]
    rng = Random(seed)
    roles = list(theme.roles)
    rng.shuffle(roles)
    victim_guest = None
    if party.victim_mode == "guest":
        victim_guest = next(guest for guest in party.guests if guest.slot == party.victim_slot)
    suspects_in = [guest for guest in party.guests if victim_guest is None or guest.slot != victim_guest.slot]
    if len(roles) < len(suspects_in):
        raise Unsolvable(["not_enough_roles"])
    culprit_guest = rng.choice(suspects_in)
    characters: list[Character] = []
    role_iter = iter(roles)
    for guest in suspects_in:
        role = next(role_iter)
        characters.append(
            Character(
                id=f"g{guest.slot}",
                guest_slot=guest.slot,
                guest_name=guest.name.strip(),
                age_range=guest.age_range,
                trait=(guest.trait or "").strip(),
                role_name=role.name,
                costume=role.costume,
                hook=role.hook,
                want=role.want,
                secret_tamer=role.secret_tamer,
                secret_adult=role.secret_adult,
                is_culprit=guest.slot == culprit_guest.slot,
                is_victim=False,
                is_suspect=True,
            )
        )
    if victim_guest is not None:
        characters.append(
            Character(
                id=f"g{victim_guest.slot}",
                guest_slot=victim_guest.slot,
                guest_name=victim_guest.name.strip(),
                age_range=victim_guest.age_range,
                trait=(victim_guest.trait or "").strip(),
                role_name=theme.victim_name,
                costume="the evening's best clothes, slightly askew",
                hook=f"Played as {theme.victim_blurb}.",
                want="You do not get a vote. You were already found.",
                secret_tamer="You are the victim. You do not investigate.",
                secret_adult="You are the victim. You do not investigate.",
                is_culprit=False,
                is_victim=True,
                is_suspect=False,
            )
        )
        victim_id = f"g{victim_guest.slot}"
    else:
        characters.append(
            Character(
                id="victim",
                guest_slot=None,
                guest_name=None,
                age_range=None,
                trait="",
                role_name=theme.victim_name,
                costume="",
                hook=theme.victim_blurb,
                want="",
                secret_tamer="",
                secret_adult="",
                is_culprit=False,
                is_victim=True,
                is_suspect=False,
            )
        )
        victim_id = "victim"

    culprit = next(c for c in characters if c.is_culprit)
    means = theme.means_adult if party.tone == "adult" else theme.means_tamer
    motive = (theme.motive_adult if party.tone == "adult" else theme.motive_tamer).format(
        role=culprit.role_name, victim=theme.victim_name
    )
    opportunity = (
        f"{culprit.role_name} was in the {theme.scene} from {clock_label(ENTER_AT)} to {clock_label(LEAVE_AT)}, "
        f"while every other suspect was signed into the {theme.alibi_place}."
    )
    clues, beats = _clues_for(theme, tuple(characters), culprit.id, seed, party.tone)
    return Skeleton(
        seed=seed,
        theme_id=theme.id,
        theme_title=theme.title,
        tone=party.tone,
        victim_id=victim_id,
        culprit_id=culprit.id,
        motive=motive,
        means=means,
        opportunity=opportunity,
        window=(WINDOW_START, WINDOW_END),
        scene=theme.scene,
        alibi_place=theme.alibi_place,
        alibi_keeper=theme.alibi_keeper,
        characters=tuple(characters),
        clues=clues,
        timeline=beats,
    )


def repair_skeleton(skeleton: Skeleton) -> Skeleton:
    """Rebuild clues for the same cast and the same culprit."""
    culprit = next((c for c in skeleton.characters if c.id == skeleton.culprit_id), None)
    if culprit is None or not culprit.is_suspect or culprit.is_victim:
        return skeleton
    theme = THEMES[skeleton.theme_id]
    clues, beats = _clues_for(theme, skeleton.characters, skeleton.culprit_id, skeleton.seed, skeleton.tone)
    return replace(skeleton, clues=clues, timeline=beats)


def generate_skeleton(party: PartyInput, seed: int) -> tuple[Skeleton, SolveReport]:
    errors = validate_party(party)
    if errors:
        raise ValueError("; ".join(errors))
    last: SolveReport | None = None
    for attempt in range(8):
        skeleton = build_skeleton(party, seed + attempt * 17)
        report = check_solvability(skeleton)
        if not report.ok:
            skeleton = repair_skeleton(skeleton)
            report = check_solvability(skeleton)
        if report.ok:
            return skeleton, report
        last = report
    raise Unsolvable(list(last.errors if last else ["unsolvable"]))
