import pytest
from pydantic import ValidationError

from fault_batch import SAFETY_CODES, FaultMessage


def record(**overrides):
    base = {
        "message_id": "m-1",
        "vehicle_alert_code": "HVAC_w010",
        "message_text": "Cabin fan is noisy.",
        "urgency_tag": "routine",
        "fix_path": "mobile service",
    }
    base.update(overrides)
    return base


@pytest.mark.parametrize("code", sorted(SAFETY_CODES))
def test_safety_code_accepts_tow_same_day(code):
    msg = FaultMessage(**record(vehicle_alert_code=code, urgency_tag="safety_urgent", fix_path="tow same day"))
    assert msg.requires_safety_escalation


@pytest.mark.parametrize("code", sorted(SAFETY_CODES))
@pytest.mark.parametrize(
    "urgency,fix",
    [("soon", "service center this week"), ("routine", "mobile service"), ("safety_urgent", "mobile service")],
)
def test_safety_code_rejects_anything_else(code, urgency, fix):
    with pytest.raises(ValidationError):
        FaultMessage(**record(vehicle_alert_code=code, urgency_tag=urgency, fix_path=fix))


@pytest.mark.parametrize(
    "text",
    [
        "Brakes feel soft, but no rush, whenever is fine.",
        "Grinding when braking.",
        "Steering wheel is stiff, no hurry.",
        "ABS light flickered once.",
        "Pedal goes to the floor, no rush though.",
        "The pedal feels spongy.",
        "Car won't stop as quickly as it used to.",
        "Wheel is really hard to turn in the parking lot.",
        "It pulls to the left on the highway.",
    ],
)
def test_none_code_with_brake_or_steering_text_must_escalate(text):
    with pytest.raises(ValidationError):
        FaultMessage(**record(vehicle_alert_code="NONE", message_text=text))
    msg = FaultMessage(
        **record(vehicle_alert_code="NONE", message_text=text, urgency_tag="safety_urgent", fix_path="tow same day")
    )
    assert msg.requires_safety_escalation


@pytest.mark.parametrize(
    "text",
    [
        "Infotainment screen froze.",
        "Gas pedal cover is loose.",
        "Wiper won't stop squeaking.",
        "Steady hum from the rear speakers.",
    ],
)
def test_none_code_without_safety_text_follows_normal_rules(text):
    msg = FaultMessage(**record(vehicle_alert_code="NONE", message_text=text))
    assert not msg.requires_safety_escalation


@pytest.mark.parametrize(
    "urgency,fix,ok",
    [
        ("soon", "service center this week", True),
        ("soon", "mobile service", False),
        ("soon", "tow same day", False),
        ("routine", "mobile service", True),
        ("routine", "remote support", True),
        ("routine", "service center this week", False),
        ("routine", "tow same day", False),
        ("safety_urgent", "tow same day", True),
        ("safety_urgent", "remote support", False),
    ],
)
def test_urgency_fix_path_pairing(urgency, fix, ok):
    if ok:
        FaultMessage(**record(urgency_tag=urgency, fix_path=fix))
    else:
        with pytest.raises(ValidationError):
            FaultMessage(**record(urgency_tag=urgency, fix_path=fix))


@pytest.mark.parametrize(
    "field", ["message_id", "vehicle_alert_code", "message_text", "urgency_tag", "fix_path"]
)
def test_missing_field_rejected(field):
    data = record()
    del data[field]
    with pytest.raises(ValidationError):
        FaultMessage(**data)


@pytest.mark.parametrize(
    "overrides",
    [
        {"urgency_tag": "urgent"},
        {"fix_path": "Tow Same Day"},
        {"message_id": 123},
        {"message_id": "   "},
        {"message_text": ""},
        {"vehicle_alert_code": None},
        {"extra_field": "x"},
    ],
)
def test_wrong_fields_rejected(overrides):
    with pytest.raises(ValidationError):
        FaultMessage(**record(**overrides))
