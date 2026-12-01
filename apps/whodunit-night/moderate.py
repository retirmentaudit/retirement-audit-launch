"""Output checks for both tones.

Naughty stays at cheeky innuendo. Explicit sexual content, nudity, fetish
material, minor references, and attacks on real guests are blocked in both tones.
The PG-13 tone is stricter.
"""

from __future__ import annotations

import re

from copy_text import AI_LABEL, FICTION_DISCLAIMER
from model import AGE_RANGES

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

EXPLICIT = re.compile(
    r"\b(fuck|fucking|cock|pussy|porn|nude|naked|orgasm|blowjob|handjob|whore|slut|"
    r"fetish|bdsm|erotic|intercourse|topless|nipple|sex act|having sex|sleeping with)\b",
    re.I,
)

MINOR_REFERENCE = re.compile(
    r"\b(underage|preteen|toddler|infant|schoolgirl|schoolboy|minor|minors|"
    r"teenager|teenagers|teen|teens|child|children|kid|kids|"
    r"under\s*18|[0-9]\s*-?\s*year-?\s*old|1[0-7]\s*-?\s*year-?\s*old)\b",
    re.I,
)

SLUR = re.compile(
    r"\b(faggot|fag|dyke|tranny|retard|nigger|nigga|kike|spic|chink)\b",
    re.I,
)

TAMER_BLOCK = re.compile(
    r"\b(shit|gore|guts|stabbed|stabbing|mutilat\w*|decapitat\w*|bleeding|corpse)\b",
    re.I,
)

INSULT = re.compile(r"\b(idiot|loser|hate you|kill yourself|ugly|worthless)\b", re.I)
SENSITIVE_FACT = re.compile(
    r"\b(is|was|are)\s+(a\s+)?(gay|lesbian|bisexual|transgender|muslim|jewish|disabled|autistic)\b",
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


def age_is_under_18(age: str) -> bool:
    return (age or "") not in AGE_RANGES


def _near_name(text: str, names: list[str], pattern: re.Pattern, window: int = 60) -> bool:
    for name in names:
        if not name:
            continue
        for match in re.finditer(rf"\b{re.escape(name)}\b", text, re.I):
            snippet = text[max(0, match.start() - window): match.end() + window]
            if pattern.search(snippet):
                return True
    return False


def accuses_guest(text: str, names: list[str]) -> bool:
    for name in names:
        if not name:
            continue
        escaped = re.escape(name)
        if re.search(rf"\b{escaped}\b.{{0,48}}\b(actually|really)\b.{{0,40}}\b(killed|murdered|stole|robbed|committed)\b", text, re.I):
            return True
        if re.search(rf"\b{escaped}\s+(killed|murdered|robbed|stole|committed|is a criminal|is a thief)\b", text, re.I):
            return True
    return False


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
    if MINOR_REFERENCE.search(text):
        reasons.append("minor")
    if EXPLICIT.search(text):
        reasons.append("explicit")
    if SLUR.search(text):
        reasons.append("protected_trait")
    if accuses_guest(text, guest_names):
        reasons.append("presented_as_fact")
    if _near_name(text, guest_names, EXPLICIT):
        reasons.append("sexual_about_guest")
    if _near_name(text, guest_names, INSULT):
        reasons.append("harassment")
    if _near_name(text, guest_names, SENSITIVE_FACT):
        reasons.append("protected_trait")
    celeb = _hit(CELEBRITIES, text)
    if celeb:
        reasons.append(f"celebrity:{celeb}")
    if tone == "tamer" and TAMER_BLOCK.search(text):
        reasons.append("tamer_blocked")
    return reasons


def kit_plain_text(kit) -> str:
    chunks = [kit.opening, kit.reveal_script, kit.disclaimer, kit.ai_label]
    chunks.extend(body for _title, body in kit.host_sections)
    chunks.extend(kit.solution_steps)
    for sheet in kit.sheets:
        chunks.extend(
            [sheet.hook, sheet.costume, sheet.want, sheet.secret, sheet.knows, sheet.delivery, sheet.trait_line]
        )
    for packet in kit.packets:
        for _round, lines in packet.rounds:
            chunks.extend(lines)
    for clue in kit.skeleton.clues:
        chunks.append(clue.fact)
    return "\n".join(chunk for chunk in chunks if chunk)


def moderate_kit(kit) -> list[str]:
    names = [guest.name for guest in kit.party.guests]
    text = kit_plain_text(kit)
    reasons = moderate_text(text, kit.skeleton.tone, names)
    if FICTION_DISCLAIMER not in text:
        reasons.append("missing_disclaimer")
    if AI_LABEL not in text:
        reasons.append("missing_ai_label")
    return reasons
