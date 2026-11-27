"""The live intake checklist.

The LLM proposes updates; this module decides what to accept. Three rules keep it trustworthy:
1. Every value must cite at least one real turn id as evidence, or it's dropped.
2. A filled field only changes when the update cites a later turn (a correction), so a flaky
   reply can't silently overwrite good data.
3. A malformed update is ignored entirely; the previous state stays.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

FIELDS: dict[str, str] = {
    "chief_complaint": "Main complaint",
    "duration": "Duration",
    "current_medicines": "Current medicines",
    "allergies": "Allergies",
    "warning_signs": "Warning signs",
    "past_conditions": "Past conditions",
}

# What the doctor must not leave the call without asking.
IMPORTANT = ("chief_complaint", "duration", "current_medicines", "allergies")


@dataclass
class Item:
    value: str | None = None
    evidence: list[str] = field(default_factory=list)

    @property
    def filled(self) -> bool:
        return bool(self.value)


@dataclass
class Intake:
    items: dict[str, Item] = field(default_factory=lambda: {k: Item() for k in FIELDS})

    def not_yet_asked(self) -> list[str]:
        return [k for k in IMPORTANT if not self.items[k].filled]

    def to_public(self) -> dict:
        return {
            "items": {
                k: {"label": FIELDS[k], **asdict(v), "filled": v.filled, "important": k in IMPORTANT}
                for k, v in self.items.items()
            },
            "not_yet_asked": [FIELDS[k] for k in self.not_yet_asked()],
        }


def _turn_number(turn_id: str) -> int:
    try:
        return int(turn_id.lstrip("L"))
    except ValueError:
        return -1


def apply_update(intake: Intake, update: object, valid_ids: set[str]) -> list[str]:
    """Merge an LLM update like {"duration": {"value": "3 days", "evidence": ["L4"]}} into intake.

    Returns the keys that changed. Never raises on bad input: a bad update changes nothing.
    """
    if not isinstance(update, dict):
        return []
    changed = []
    for key, proposal in update.items():
        if key not in FIELDS or not isinstance(proposal, dict):
            continue
        value = proposal.get("value")
        evidence = proposal.get("evidence")
        if not isinstance(value, str) or not value.strip() or not isinstance(evidence, list):
            continue
        evidence = [e for e in evidence if isinstance(e, str) and e in valid_ids]
        if not evidence:
            continue  # rule 1: no real evidence, no value
        current = intake.items[key]
        if current.filled:
            newest_new = max(_turn_number(e) for e in evidence)
            newest_old = max((_turn_number(e) for e in current.evidence), default=-1)
            if newest_new <= newest_old or value.strip() == current.value:
                continue  # rule 2: only a later turn may correct a filled field
        intake.items[key] = Item(value=value.strip(), evidence=sorted(set(evidence), key=_turn_number))
        changed.append(key)
    return changed
