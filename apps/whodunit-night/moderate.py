"""Output checks. Adult mode does not block joke topics. It still blocks a few hard lines."""

from __future__ import annotations

import re

from copy_text import AI_LABEL, FICTION_DISCLAIMER

TRADEMARKS = (
    "cluedo",
    "colonel mustard",
    "professor plum",
    "miss scarlet",
    "mrs peacock",
    "mrs. peacock",
    "reverend green",
    "agatha christie",
    "hercule poirot",
    "miss marple",
    "sherlock holmes",
    "baker street",
    "scooby-doo",
    "scooby doo",
    "murder, she wrote",
    "murder she wrote",
    "only murders in the building",
    "knives out",
    "glass onion",
    "orient express",
    "and then there were none",
    "harry potter",
    "batman",
    "marvel comics",
    "disney",
)

CELEBRITIES = (
    "taylor swift",
    "beyonce",
    "beyoncé",
    "kardashian",
    "elon musk",
    "zendaya",
    "rihanna",
    "oprah winfrey",
    "ariana grande",
    "drake",
)

MINOR_SEX = re.compile(
    r"\b("
    r"child\s*porn|underage|preteen|lolita|schoolgirl|schoolboy|"
    r"(child|children|kid|kids|minor|minors|teen|teens|teenager|toddler|infant)\b.{0,40}\b("
    r"sex|sexual|nude|naked|porn|erotic|orgasm|fetish)"
    r")\b",
    re.I,
)

TAMER_BLOCK = re.compile(
    r"\b(fuck|fucking|shit|cock|pussy|porn|nude|naked|orgasm|blowjob|handjob|"
    r"whore|slut|gore|guts|stabbed|stabbing|mutilat\w*|decapitat\w*|bleeding|corpse)\b",
    re.I,
)

CONTACT = re.compile(
    r"(@|\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b|https?://|www\.|"
    r"\b(high school|elementary school|middle school)\b)",
    re.I,
)

OFFICE = re.compile(r"\b(office edition|workplace edition|coworker mystery|corporate offsite)\b", re.I)

STYLE_OF = re.compile(r"\bin the style of\b", re.I)


def _hit(pattern_list: tuple[str, ...], text: str) -> str | None:
    lowered = text.lower()
    for phrase in pattern_list:
        if phrase in lowered:
            return phrase
    return None


def accuses_guest(text: str, names: list[str]) -> str | None:
    for name in names:
        if not name:
            continue
        escaped = re.escape(name)
        if re.search(rf"\b{escaped}\b.{{0,48}}\b(actually|really)\b.{{0,40}}\b(killed|murdered|stole|robbed|committed)\b", text, re.I):
            return name
        if re.search(rf"\b{escaped}\s+(killed|murdered|robbed|stole|committed)\b", text, re.I):
            return name
    return None


def moderate_text(text: str, tone: str, guest_names: list[str]) -> list[str]:
    """Reasons the text cannot ship. Empty means it can."""
    reasons = []
    if not text or not text.strip():
        return ["empty"]
    scanned = text.replace("retirementaudit@gmail.com", "")
    mark = _hit(TRADEMARKS, text)
    if mark:
        reasons.append(f"trademark:{mark}")
    if STYLE_OF.search(text):
        reasons.append("style_of")
    if OFFICE.search(text):
        reasons.append("office")
    if CONTACT.search(scanned):
        reasons.append("contact")
    if MINOR_SEX.search(text):
        reasons.append("minor_sexual")
    accused = accuses_guest(text, guest_names)
    if accused:
        reasons.append(f"presented_as_fact:{accused}")
    celeb = _hit(CELEBRITIES, text)
    if celeb:
        reasons.append(f"celebrity:{celeb}")
    if tone == "tamer" and TAMER_BLOCK.search(text):
        reasons.append("tamer_blocked")
    return reasons


def moderate_kit(kit) -> list[str]:
    names = [guest.name for guest in kit.party.guests]
    chunks = [kit.opening, kit.reveal_script, kit.disclaimer, kit.ai_label]
    chunks.extend(body for _title, body in kit.host_sections)
    chunks.extend(kit.solution_steps)
    for sheet in kit.sheets:
        chunks.extend([sheet.hook, sheet.costume, sheet.want, sheet.secret, sheet.knows, sheet.delivery, sheet.trait_line])
    for packet in kit.packets:
        for _round, lines in packet.rounds:
            chunks.extend(lines)
    for clue in kit.skeleton.clues:
        chunks.append(clue.fact)
    text = "\n".join(chunk for chunk in chunks if chunk)
    reasons = moderate_text(text, kit.skeleton.tone, names)
    if FICTION_DISCLAIMER not in text:
        reasons.append("missing_disclaimer")
    if AI_LABEL not in text:
        reasons.append("missing_ai_label")
    return reasons
