import json
import sys
from datetime import datetime

import pytest

sys.path.insert(0, "backend")

from routes_api.app import parse_request  # noqa: E402
from trains_api import app as trains  # noqa: E402

NOW = datetime(2026, 12, 14, 10, 0)


def test_train_lookup(monkeypatch):
    assert trains.handler({"pathParameters": {"number": "12"}}, None)["statusCode"] == 400
    monkeypatch.setattr(trains, "load_train", lambda n: None)
    assert trains.handler({"pathParameters": {"number": "12034"}}, None)["statusCode"] == 404
    items = [
        {"trainNo": "12034", "seq": 0, "name": "Shatabdi", "type": "Shatabdi Express", "runDays": ["mon"]},
        {"trainNo": "12034", "seq": 1, "stationCode": "NDLS", "stationName": "New Delhi", "departure": "15:40"},
        {"trainNo": "12034", "seq": 2, "stationCode": "CNB", "stationName": "Kanpur Central", "arrival": "20:50"},
    ]
    monkeypatch.setattr(trains, "load_train", lambda n: items)
    body = json.loads(trains.handler({"pathParameters": {"number": "12034"}}, None)["body"])
    assert body["name"] == "Shatabdi" and [s["code"] for s in body["stops"]] == ["NDLS", "CNB"]


def test_route_request_by_date_and_after():
    f, t, ready = parse_request({"from": "ndls", "to": "bsb", "date": "2026-12-15"}, NOW)
    assert (f, t) == ("NDLS", "BSB") and ready == datetime(2026, 12, 15, 0, 0)
    _, _, today_ready = parse_request({"from": "NDLS", "to": "BSB", "date": "2026-12-14"}, NOW)
    assert today_ready == NOW
    _, _, after = parse_request({"from": "CNB", "to": "PRYJ", "after": "2026-12-14T21:00:00"}, NOW)
    assert after == datetime(2026, 12, 14, 21, 10)


def test_bad_route_requests():
    bad = [
        {"from": "N", "to": "CNB", "date": "2026-12-15"},
        {"from": "NDLS", "to": "NDLS", "date": "2026-12-15"},
        {"from": "NDLS", "to": "CNB"},
        {"from": "NDLS", "to": "CNB", "date": "2025-01-01"},
    ]
    for body in bad:
        with pytest.raises(ValueError):
            parse_request(body, NOW)