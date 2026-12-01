"""Shared records for a Whodunit Night kit. No network calls."""

from __future__ import annotations

from dataclasses import dataclass

# One evening clock for every setting. Minutes from midnight.
WINDOW_START = 21 * 60 + 10
WINDOW_END = 21 * 60 + 25
ALIBI_AT = 21 * 60 + 12
HERRING_AT = 20 * 60 + 40
ENTER_AT = 21 * 60 + 11
LEAVE_AT = 21 * 60 + 19
KEY_AT = 21 * 60 + 6
FOUND_AT = 21 * 60 + 20

AGE_RANGES = ("18-24", "25-34", "35-44", "45-54", "55-64", "65+")
TONES = ("adult", "tamer")
DEFAULT_TONE = "tamer"


def clock_label(minutes: int) -> str:
    hour, minute = divmod(int(minutes), 60)
    suffix = "p.m." if hour >= 12 else "a.m."
    hour12 = hour % 12 or 12
    return f"{hour12}:{minute:02d} {suffix}"


@dataclass(frozen=True)
class GuestInput:
    slot: int
    name: str
    age_range: str
    trait: str = ""


@dataclass(frozen=True)
class PartyInput:
    theme_id: str
    vibe: str
    tone: str
    guests: tuple[GuestInput, ...]
    victim_mode: str = "npc"
    victim_slot: int | None = None
    host_attested: bool = False
    guests_attested: bool = False
    warning_acked: bool = False


@dataclass(frozen=True)
class Character:
    id: str
    guest_slot: int | None
    guest_name: str | None
    age_range: str | None
    trait: str
    role_name: str
    costume: str
    hook: str
    want: str
    secret_tamer: str
    secret_adult: str
    is_culprit: bool
    is_victim: bool
    is_suspect: bool


@dataclass(frozen=True)
class Clue:
    id: str
    round: int
    kind: str
    dimension: str
    rules_out: tuple[str, ...]
    points_at: str | None
    holder: str
    when_minutes: int | None
    where: str
    source_is_npc: bool
    fact: str


@dataclass(frozen=True)
class Beat:
    clock_minutes: int
    where: str
    actor_id: str | None
    fact: str


@dataclass(frozen=True)
class Skeleton:
    seed: int
    theme_id: str
    theme_title: str
    tone: str
    victim_id: str
    culprit_id: str
    motive: str
    means: str
    opportunity: str
    window: tuple[int, int]
    scene: str
    alibi_place: str
    alibi_keeper: str
    characters: tuple[Character, ...]
    clues: tuple[Clue, ...]
    timeline: tuple[Beat, ...]


@dataclass(frozen=True)
class Sheet:
    character_id: str
    role_name: str
    played_by: str | None
    hook: str
    costume: str
    want: str
    secret: str
    knows: str
    delivery: str
    trait_line: str
    is_culprit: bool
    is_victim: bool


@dataclass(frozen=True)
class Packet:
    character_id: str
    played_by: str | None
    role_name: str
    rounds: tuple[tuple[int, tuple[str, ...]], ...]


@dataclass(frozen=True)
class Kit:
    party: PartyInput
    skeleton: Skeleton
    opening: str
    sheets: tuple[Sheet, ...]
    packets: tuple[Packet, ...]
    host_sections: tuple[tuple[str, str], ...]
    reveal_script: str
    solution_steps: tuple[str, ...]
    disclaimer: str
    ai_label: str
    prose_source: str
    seed: int


@dataclass(frozen=True)
class SolveReport:
    ok: bool
    errors: tuple[str, ...]
    remaining: tuple[str, ...]
    eliminated: tuple[str, ...]
