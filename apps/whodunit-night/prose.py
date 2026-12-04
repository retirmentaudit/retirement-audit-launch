"""Turn a solved skeleton into the words the table will read.

Clue cards keep the checked facts intact. The scene, the booklets, and the
reveal are written around those facts. They are not allowed to add a second
culprit or to say a real guest did it.
"""

from __future__ import annotations

import json
from dataclasses import replace

from cast_bank import THEMES
from copy_text import AI_LABEL, FICTION_DISCLAIMER, PRICE_LABEL
from openai_guard import PROMPT_RULES
from engine import check_solvability
from model import ALIBI_AT, WINDOW_END, WINDOW_START, Kit, Packet, PartyInput, Sheet, Skeleton, clock_label
from moderate import moderate_text

DELIVERY = {
    "adult": (
        "Deny it with a grin.",
        "Flirt with the accusation, then ask a sharper question.",
        "Act helpful and a little vain.",
        "Take offense, then offer a toast.",
        "Blame the noise, not a person, until the next round.",
    ),
    "tamer": (
        "Deny it politely.",
        "Act helpful.",
        "Look offended, then laugh.",
        "Ask one careful question.",
        "Change the subject to the toast.",
    ),
}


def _delivery(tone: str, seed: int, slot: int) -> str:
    choices = DELIVERY["adult" if tone == "adult" else "tamer"]
    return choices[(seed + slot) % len(choices)]


def _trait_line(role: str, guest: str | None, trait: str, tone: str, names: list[str]) -> str:
    trait = (trait or "").strip()
    if not trait or not guest:
        return ""
    line = (
        f"Inside joke, played as fiction and not a real event: the character {role} "
        f"is teased with this line the host supplied: \"{trait}\". {guest} has not done this."
    )
    if moderate_text(line, tone, names):
        return ""
    return line


def _sheet(skeleton: Skeleton, character, include_traits: bool) -> Sheet:
    theme = THEMES[skeleton.theme_id]
    guest = character.guest_name
    names = [c.guest_name for c in skeleton.characters if c.guest_name]
    tone = skeleton.tone
    if character.is_victim and guest:
        secret = (
            f"You are playing {character.role_name}, already found in the {theme.scene} before round one. "
            f"You do not investigate. Ham up being unavailable. {guest} has not been hurt. This is a game."
        )
        knows = "You sit out the clue rounds. You may groan theatrically when the reveal is read. You do not know the solution unless the host tells you."
        trait = ""
    elif character.is_culprit and guest:
        secret = (
            f"You did it, in the game. The person playing you ({guest}) did not. "
            f"Means: {skeleton.means}. Motive: {skeleton.motive}. "
            "Do not confess until the host reads the reveal. If someone accuses you early, ask for the next round."
        )
        knows = (
            f"You were in the {theme.scene} from {clock_label(WINDOW_START)} onward and you are not in the "
            f"{theme.alibi_place} book. You know the means. No one else did it."
        )
        trait = _trait_line(character.role_name, guest, character.trait, tone, names) if include_traits else ""
    else:
        base = character.secret_adult if tone == "adult" else character.secret_tamer
        secret = f"{base} This is the character's secret, not something {guest} did."
        knows = (
            f"You were signed into the {theme.alibi_place} at {clock_label(ALIBI_AT)} by {theme.alibi_keeper}, "
            f"who is not a guest. You know your own secret. You do not know who did it."
        )
        trait = _trait_line(character.role_name, guest, character.trait, tone, names) if include_traits else ""
    return Sheet(
        character_id=character.id,
        role_name=character.role_name,
        played_by=guest,
        hook=character.hook,
        costume=character.costume,
        want=character.want,
        secret=secret,
        knows=knows,
        delivery=_delivery(tone, skeleton.seed, character.guest_slot or 0),
        trait_line=trait,
        is_culprit=character.is_culprit,
        is_victim=character.is_victim,
    )


def _packets(skeleton: Skeleton) -> tuple[Packet, ...]:
    suspects = [c for c in skeleton.characters if c.is_suspect]
    packets = []
    for character in sorted(suspects, key=lambda c: c.guest_slot or 0):
        rounds = []
        for round_no in (1, 2, 3):
            lines = []
            for clue in sorted(skeleton.clues, key=lambda c: c.id):
                if clue.holder != character.id or clue.round != round_no:
                    continue
                lines.append(
                    f"Read this when round {round_no} starts. {clue.fact} This card is fiction for the game."
                )
            rounds.append((round_no, tuple(lines)))
        packets.append(
            Packet(
                character_id=character.id,
                played_by=character.guest_name,
                role_name=character.role_name,
                rounds=tuple(rounds),
            )
        )
    return tuple(packets)


def solution_steps(skeleton: Skeleton) -> tuple[str, ...]:
    by_id = {c.id: c for c in skeleton.characters}
    steps = []
    for clue in sorted(skeleton.clues, key=lambda c: c.id):
        if clue.kind != "eliminates":
            continue
        person = by_id[clue.rules_out[0]]
        played = f" (played by {person.guest_name})" if person.guest_name else ""
        steps.append(f"Cleared: {person.role_name}{played}. {clue.fact}")
    for clue in sorted(skeleton.clues, key=lambda c: c.id):
        if clue.kind != "red_herring":
            continue
        person = by_id[clue.points_at]
        steps.append(
            f"Red herring set aside: {clue.fact} {person.role_name} is still cleared by an independent alibi."
        )
    culprit = by_id[skeleton.culprit_id]
    played = f" (played by {culprit.guest_name})" if culprit.guest_name else ""
    support = [c.fact for c in skeleton.clues if c.kind == "supports"]
    steps.append(
        f"Left standing: {culprit.role_name}{played}. " + " ".join(support)
    )
    return tuple(steps)


def _opening(party: PartyInput, skeleton: Skeleton) -> str:
    theme = THEMES[skeleton.theme_id]
    scene = theme.opening_adult if party.tone == "adult" else theme.opening_tamer
    vibe = (party.vibe or "").strip()
    extra = f"\n\nThe host asked for this mood, played as fiction: {vibe}." if vibe else ""
    tone = (
        "\n\nCheeky innuendo about the characters. Nothing here is explicit, and nothing here is true about the players."
        if party.tone == "adult"
        else "\n\nPG-13 banter about the characters. Nothing here is explicit, and nothing here is true about the players."
    )
    return f"{scene}{extra}{tone}\n\n{FICTION_DISCLAIMER} {AI_LABEL}"


def _host_sections(skeleton: Skeleton, steps: tuple[str, ...]) -> tuple[tuple[str, str], ...]:
    window = f"{clock_label(WINDOW_START)} to {clock_label(WINDOW_END)}"
    tone_note = (
        "Cheeky innuendo about fictional characters only. The players have not done any of this."
        if skeleton.tone == "adult"
        else "PG-13 banter about fictional characters only. The players have not done any of this."
    )
    setup = (
        f"{tone_note} {FICTION_DISCLAIMER} {AI_LABEL} "
        "Print the character booklets single-sided and hand each player only their own page. "
        "Keep this host guide and the last page for yourself. "
        f"The trouble in the story happens between {window}. "
        "Do not read the solution aloud until after the vote."
    )
    timing = (
        "Give the room about 10 minutes for costumes, the rules, and the opening. "
        "Run three rounds of about 15 minutes. In each round, every investigator reads only that round "
        "of their packet. Then let them argue. After round three, take a vote, and only then read the reveal."
    )
    run = (
        "If someone solves it early, let them argue and still play the remaining rounds. "
        "The last round is what removes the framed characters. "
        "Players may edit nothing on the night except their own performance. "
        "Ages are not printed on the booklets."
    )
    repair = (
        "If a kit is broken or unusable, regenerate it free from the app. "
        f"If the new kit is still unusable, email retirementaudit@gmail.com and we will refund the ${PRICE_LABEL}. "
        f"The checked answer has {len(steps)} steps and is on the last page."
    )
    return (
        ("Before you start", setup),
        ("Timing", timing),
        ("How to run the rounds", run),
        ("If the kit is unusable", repair),
    )


def _reveal(skeleton: Skeleton, steps: tuple[str, ...]) -> str:
    culprit = next(c for c in skeleton.characters if c.id == skeleton.culprit_id)
    lines = [
        "Read this only after the vote.",
        f"The character who did it is {culprit.role_name}, played by {culprit.guest_name}. "
        f"{culprit.guest_name} has not done this. It is a part in a game.",
        f"Motive: {skeleton.motive}.",
        f"Means: {skeleton.means}.",
        f"Opportunity: {skeleton.opportunity}.",
    ]
    lines.extend(steps)
    lines.append(FICTION_DISCLAIMER)
    lines.append(AI_LABEL)
    return "\n\n".join(lines)


def write_prose(party: PartyInput, skeleton: Skeleton, include_traits: bool = True) -> Kit:
    report = check_solvability(skeleton)
    if not report.ok:
        raise RuntimeError("refusing to write prose for an unsolved plot: " + "; ".join(report.errors))
    steps = solution_steps(skeleton)
    playable = [c for c in skeleton.characters if c.guest_name]
    playable.sort(key=lambda c: c.guest_slot or 0)
    sheets = tuple(_sheet(skeleton, character, include_traits) for character in playable)
    return Kit(
        party=party,
        skeleton=skeleton,
        opening=_opening(party, skeleton),
        sheets=sheets,
        packets=_packets(skeleton),
        host_sections=_host_sections(skeleton, steps),
        reveal_script=_reveal(skeleton, steps),
        solution_steps=steps,
        disclaimer=FICTION_DISCLAIMER,
        ai_label=AI_LABEL,
        prose_source="template",
        seed=skeleton.seed,
    )


def preview_public_text(kit: Kit) -> str:
    """Cast list and opening only. No secrets, no clue facts, no solution."""
    lines = [kit.opening, ""]
    for sheet in kit.sheets:
        if not sheet.played_by:
            continue
        lines.append(f"{sheet.played_by} is playing {sheet.role_name}. {sheet.hook}")
    return "\n".join(lines)


def refresh_delivery(kit: Kit, character_id: str, salt: int) -> Kit:
    sheets = []
    for sheet in kit.sheets:
        if sheet.character_id != character_id:
            sheets.append(sheet)
            continue
        slot = next(c.guest_slot or 0 for c in kit.skeleton.characters if c.id == character_id)
        sheets.append(replace(sheet, delivery=_delivery(kit.skeleton.tone, kit.seed + salt, slot)))
    return replace(kit, sheets=tuple(sheets))


def replace_sheet_field(kit: Kit, character_id: str, field: str, value: str) -> Kit:
    if field not in {"hook", "costume", "want", "secret", "knows", "delivery", "trait_line"}:
        raise ValueError(field)
    sheets = []
    for sheet in kit.sheets:
        if sheet.character_id == character_id:
            sheets.append(replace(sheet, **{field: value.strip()}))
        else:
            sheets.append(sheet)
    return replace(kit, sheets=tuple(sheets))


def polish_opening(client, kit: Kit, safety_id: str) -> Kit:
    """Optional wording pass. store=false. The hashed id is not an email or a guest name."""
    if client is None or not safety_id:
        return kit
    payload = {
        "tone": "cheeky" if kit.skeleton.tone == "adult" else "pg-13",
        "opening": kit.opening,
        "roles": [sheet.role_name for sheet in kit.sheets],
        "keep_sentence": FICTION_DISCLAIMER,
    }
    instructions = (
        "Rewrite only the opening paragraph of a party game so it sounds vivid. "
        "Do not name who did it. Do not use trademarked mystery titles or real celebrities. "
        f"{PROMPT_RULES} "
        "The PG-13 tone is stricter than the cheeky tone. Return JSON with one key, opening."
    )
    try:
        response = client.responses.create(
            model="gpt-4.1-mini",
            temperature=0.4,
            store=False,
            safety_identifier=safety_id,
            instructions=instructions,
            input=json.dumps(payload),
        )
        raw = (getattr(response, "output_text", "") or "").strip()
        data = json.loads(raw)
        opening = str(data.get("opening") or "").strip()
    except Exception:
        return kit
    if FICTION_DISCLAIMER not in opening or AI_LABEL not in opening:
        return kit
    if "You did it" in opening:
        return kit
    for clue in kit.skeleton.clues:
        if clue.kind != "color" and clue.fact in opening:
            return kit
    candidate = replace(kit, opening=opening, prose_source="polished")
    from moderate import moderate_kit

    if moderate_kit(candidate):
        return kit
    return candidate
