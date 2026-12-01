"""OpenAI calls for Whodunit Night.

The Moderation API classifies a finished kit before it is shown. A hashed id
goes out with each call. Guest names, ages, and emails do not go out as the id.
Outputs are not stored for training.
"""

from __future__ import annotations

import hashlib

MODERATION_MODEL = "omni-moderation-latest"

# Shown to the model as rules, not as a request to evade them.
PROMPT_RULES = (
    "Follow these rules. Do not look for a way around them. "
    "Write cheeky innuendo and party humor about fictional characters only. "
    "No explicit sexual content, no nudity, and no fetish material. "
    "No harassment, no defamation, and no humiliating false facts about real guests. "
    "Nothing sexual about a named guest. The guest is only the player of a character. "
    "Nothing involving anyone under 18. Do not infer race, religion, health, sexuality, or disability. "
    "Keep the fiction disclaimer sentence exactly."
)


def safety_identifier(stable_id: str) -> str:
    """SHA-256 of an account id or a session id. Not an email and not a guest name."""
    return hashlib.sha256(stable_id.encode("utf-8")).hexdigest()


def _categories(result) -> list[str]:
    rows = getattr(result, "results", None)
    if rows is None and isinstance(result, dict):
        rows = result.get("results")
    if not rows:
        return ["openai:unreadable"]
    first = rows[0]
    flagged = first.get("flagged") if isinstance(first, dict) else getattr(first, "flagged", False)
    raw = first.get("categories") if isinstance(first, dict) else getattr(first, "categories", None)
    if hasattr(raw, "model_dump"):
        items = raw.model_dump().items()
    elif isinstance(raw, dict):
        items = raw.items()
    elif hasattr(raw, "__dict__"):
        items = vars(raw).items()
    else:
        items = []
    names = [f"openai:{str(key).replace('/', '_')}" for key, value in items if value]
    if flagged and not names:
        names.append("openai:flagged")
    if not flagged:
        return []
    return names


def classify_text(client, text: str, safety_id: str) -> list[str]:
    """Return OpenAI category codes when the kit is flagged. Empty means it can be shown.

    The moderation endpoint has no safety_identifier field. The id is sent on the
    OpenAI-Safety-Identifier header so the call still carries a stable hashed user.
    """
    if client is None:
        return ["openai:unavailable"]
    if not safety_id or len(safety_id) < 32:
        return ["openai:missing_safety_id"]
    try:
        result = client.moderations.create(
            model=MODERATION_MODEL,
            input=text[:20000],
            extra_headers={"OpenAI-Safety-Identifier": safety_id},
        )
    except Exception:
        return ["openai:unavailable"]
    return _categories(result)
