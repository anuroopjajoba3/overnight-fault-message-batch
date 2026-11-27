"""Pydantic model and safety rules for one overnight fault message."""

from __future__ import annotations

import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

UrgencyTag = Literal["safety_urgent", "soon", "routine"]
FixPath = Literal[
    "tow same day",
    "service center this week",
    "mobile service",
    "remote support",
]

SAFETY_CODES: frozenset[str] = frozenset(
    {"BRK_a001", "BRK_w003", "ABS_w002", "ESP_w003", "EPAS_a191", "EPAS_w202"}
)
NO_CODE = "NONE"

# Brake or steering trouble described in free text. Deliberately broad:
# a false positive escalates to a tow, a false negative leaves an unsafe car on the road.
BRAKE_OR_STEERING = re.compile(
    r"\b(brak\w*|abs|steer\w*|epas)\b"
    # Brake trouble described without the word "brake".
    r"|\bpedal\b.*\b(floor|soft|spongy|sinks?|sinking)\b"
    r"|\b(can'?t|cannot|won'?t|wouldn'?t|didn'?t|not)\s+stop(ping)?\b(?!\s+\w+ing\b)"
    # Steering trouble described without the word "steering".
    r"|\bwheel\b.*\b(stiff|locked|locks|hard to turn|heavy)\b"
    r"|\bpulls?\s+(hard\s+)?to\s+the\s+(left|right)\b",
    re.IGNORECASE,
)

ALLOWED_FIX_PATHS: dict[str, frozenset[str]] = {
    "safety_urgent": frozenset({"tow same day"}),
    "soon": frozenset({"service center this week"}),
    "routine": frozenset({"mobile service", "remote support"}),
}

NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


def describes_brake_or_steering(text: str) -> bool:
    return BRAKE_OR_STEERING.search(text) is not None


class FaultMessage(BaseModel):
    """One fault message. Missing, extra, mistyped or rule-breaking records are rejected."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    message_id: NonEmptyStr
    vehicle_alert_code: NonEmptyStr
    message_text: NonEmptyStr
    urgency_tag: UrgencyTag
    fix_path: FixPath

    @property
    def requires_safety_escalation(self) -> bool:
        if self.vehicle_alert_code in SAFETY_CODES:
            return True
        return self.vehicle_alert_code == NO_CODE and describes_brake_or_steering(
            self.message_text
        )

    @model_validator(mode="after")
    def _check_rules(self) -> FaultMessage:
        if self.requires_safety_escalation and (
            self.urgency_tag != "safety_urgent" or self.fix_path != "tow same day"
        ):
            reason = (
                f"safety code {self.vehicle_alert_code}"
                if self.vehicle_alert_code in SAFETY_CODES
                else "code NONE with brake/steering trouble in message_text"
            )
            raise ValueError(
                f"{reason} requires urgency_tag 'safety_urgent' and fix_path "
                f"'tow same day', got {self.urgency_tag!r} / {self.fix_path!r}"
            )

        allowed = ALLOWED_FIX_PATHS[self.urgency_tag]
        if self.fix_path not in allowed:
            raise ValueError(
                f"urgency_tag {self.urgency_tag!r} requires fix_path in "
                f"{sorted(allowed)}, got {self.fix_path!r}"
            )
        return self
