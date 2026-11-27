# Overnight Fault Message Batch

A Pydantic model (`fault_batch.FaultMessage`) that validates one fault message against the batch rules.

## Fields

| Field | Type |
|---|---|
| `message_id` | non-empty string |
| `vehicle_alert_code` | non-empty string (`NONE` when there's no code) |
| `message_text` | non-empty string |
| `urgency_tag` | `safety_urgent` \| `soon` \| `routine` |
| `fix_path` | `tow same day` \| `service center this week` \| `mobile service` \| `remote support` |

Records with missing fields, extra fields, wrong types, or values outside these lists are rejected.

## Rules

- Safety codes `BRK_a001`, `BRK_w003`, `ABS_w002`, `ESP_w003`, `EPAS_a191` and `EPAS_w202` must be `safety_urgent` with `tow same day`.
- Code `NONE` whose `message_text` mentions brake or steering trouble must also be `safety_urgent` with `tow same day`, even if the owner says there's no rush.
  The text check matches:
  - **Words:** brake, braking, ABS, steering and EPAS.
  - **Plain-language brake trouble:** a pedal that goes to the floor or feels soft or spongy, or a car that won't or can't stop.
  - **Plain-language steering trouble:** a wheel that is stiff, heavy, locked or hard to turn, or a car that pulls to the left or right.

  It matches wording, not meaning, so negations like "no brake issues" still escalate (the safe direction).
- `soon` must use `service center this week`.
- `routine` must use `mobile service` or `remote support`.
- `safety_urgent` must use `tow same day`.

## Usage

```python
from fault_batch import FaultMessage

msg = FaultMessage.model_validate(record_dict)  # raises pydantic.ValidationError if it breaks a rule
```

## How this was built

This repo was generated with Claude Code from the following prompt:

> Create a new Python repo in this folder for the Overnight Fault Message Batch rules. Use Pydantic.
>
> Write a Pydantic model for one fault message with these fields: message_id, vehicle_alert_code, message_text, urgency_tag and fix_path.
>
> urgency_tag must be one of: safety_urgent, soon, routine.
> fix_path must be one of: tow same day, service center this week, mobile service, remote support.
>
> Safety rules:
> - BRK_a001, BRK_w003, ABS_w002, ESP_w003, EPAS_a191 and EPAS_w202 are safety codes. A message with any of them must be safety_urgent with fix_path tow same day.
> - A message with code NONE whose message_text describes brake or steering trouble is also safety_urgent with fix_path tow same day, even if the owner says no rush.
> - soon uses service center this week. routine uses mobile service or remote support.
>
> Reject records with missing or wrong fields.

### One change made to the output

The first version only flagged a `NONE`-code message as brake/steering trouble if it used words like "brake", "steering", "ABS" or "EPAS". A message such as "pedal goes to the floor, no rush" would have slipped through as routine. After review, I asked Claude Code to also match plain-language descriptions of brake trouble (pedal to the floor, soft or spongy pedal, car won't or can't stop) and steering trouble (wheel stiff, heavy, locked or hard to turn, car pulls left or right).

The first attempt also flagged "Wiper won't stop squeaking", so the "won't stop" pattern was narrowed to ignore "stop" followed by an "-ing" word. Tests now cover both the new phrases and look-alike messages that must not be flagged.

A smaller fix was also made: `Annotated` is now imported from the standard-library `typing` module instead of `typing_extensions`, which isn't a declared dependency.

## Development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
pytest
```
