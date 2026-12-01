"""Write the two sample kits. Run from this folder: python3 export_samples.py"""

from __future__ import annotations

import json
from pathlib import Path

from engine import check_solvability
from generate import generate_kit
from parties import sample_party
from prose import preview_public_text
from serialize import kit_to_dict

OUT = Path(__file__).resolve().parent / "samples"


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for tone, filename in (("tamer", "pg13.json"), ("adult", "cheeky.json")):
        party, seed = sample_party(tone)
        kit = generate_kit(party, seed)
        report = check_solvability(kit.skeleton)
        if not report.ok:
            raise SystemExit(report.errors)
        culprit = next(character for character in kit.skeleton.characters if character.is_culprit)
        payload = {
            "summary": {
                "tone": tone,
                "seed": seed,
                "theme": kit.skeleton.theme_title,
                "solvability_ok": report.ok,
                "culprit_role": culprit.role_name,
                "culprit_played_by": culprit.guest_name,
                "eliminated": [
                    character.role_name
                    for character in kit.skeleton.characters
                    if character.is_suspect and not character.is_culprit
                ],
                "opening": kit.opening,
                "cast": [
                    {"played_by": sheet.played_by, "role": sheet.role_name, "hook": sheet.hook}
                    for sheet in kit.sheets
                ],
                "preview": preview_public_text(kit),
            },
            "kit": kit_to_dict(kit),
        }
        (OUT / filename).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(filename, culprit.role_name, "played by", culprit.guest_name)


if __name__ == "__main__":
    main()
