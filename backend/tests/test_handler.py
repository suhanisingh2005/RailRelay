import json
import sys

sys.path.insert(0, "backend")

from check_journey import app  # noqa: E402

TRAIN = [
    {"trainNo": "11111", "seq": 0, "name": "Test", "runDays": ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]},
    {"trainNo": "11111", "seq": 1, "stationCode": "NDLS", "departure": "16:00", "departureDayOffset": 0},
    {"trainNo": "11111", "seq": 2, "stationCode": "CNB", "arrival": "20:50", "arrivalDayOffset": 0},
]


def event(body):
    return {"body": json.dumps(body)}


def test_bad_json_is_400():
    assert app.handler({"body": "nope"}, None)["statusCode"] == 400


def test_too_many_legs_is_400():
    leg = {"train": "11111", "from": "NDLS", "to": "CNB"}
    out = app.handler(event({"date": "2026-12-14", "legs": [leg] * 5}), None)
    assert out["statusCode"] == 400


def test_bad_train_number_is_400():
    legs = [{"train": "12", "from": "NDLS", "to": "CNB"}]
    assert app.handler(event({"date": "2026-12-14", "legs": legs}), None)["statusCode"] == 400


def test_valid_request_returns_verdict(monkeypatch):
    monkeypatch.setattr(app, "load_train", lambda no: TRAIN)
    monkeypatch.setattr(app, "load_live", lambda no, origin: None)
    legs = [{"train": "11111", "from": "ndls", "to": "cnb"}]
    out = app.handler(event({"date": "2026-12-14", "legs": legs}), None)
    body = json.loads(out["body"])
    assert out["statusCode"] == 200 and body["legs"][0]["ok"] is True