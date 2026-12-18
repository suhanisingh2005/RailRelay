import sys
from monitor.app import check_one, split_unsubscribed  # noqa: E402

sys.path.insert(0, "backend")

from datetime import datetime  # noqa: E402

from monitor.app import check_one  # noqa: E402

ALL = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def stop(code, seq, arr=None, dep=None):
    s = {"stationCode": code, "seq": seq}
    if arr:
        s["arrival"], s["arrivalDayOffset"] = arr, 0
    if dep:
        s["departure"], s["departureDayOffset"] = dep, 0
    return s


TRAINS = {
    "11111": [{"trainNo": "11111", "seq": 0, "name": "A", "runDays": ALL},
              stop("NDLS", 1, dep="16:00"), stop("CNB", 2, arr="20:50")],
    "22222": [{"trainNo": "22222", "seq": 0, "name": "B", "runDays": ALL},
              stop("CNB", 1, dep="21:35"), stop("PRYJ", 2, arr="23:55")],
}
ITEM = {
    "journeyId": "abc", "date": "2026-12-12", "state": {},
    "legs": [{"train": "11111", "from": "NDLS", "to": "CNB"},
             {"train": "22222", "from": "CNB", "to": "PRYJ"}],
}


def load_train(no):
    return TRAINS.get(no)


def live_late(no, origin):
    if no != "11111":
        return None
    return {"success": True, "data": {"startDate": "2026-12-12", "status": "running",
                                      "delayMinutes": 40, "route": []}}


def test_alerts_when_connection_breaks():
    now = datetime(2026, 12, 12, 15, 0)
    result, messages, state = check_one(ITEM, now, load_train, live_late)
    assert any("MISSED" in m for m in messages)
    assert state["connections"]["CNB"] == "missed"


def test_outside_travel_window_does_nothing():
    now = datetime(2026, 12, 11, 8, 0)
    assert check_one(ITEM, now, load_train, live_late) is None


def test_ignore_window_forces_a_check():
    now = datetime(2026, 12, 11, 8, 0)
    assert check_one(ITEM, now, load_train, live_late, ignore_window=True) is not None


def test_already_alerted_stays_quiet():
    item = dict(ITEM, state={"connections": {"CNB": "missed"}, "boarding_delay": 30})
    now = datetime(2026, 12, 12, 15, 0)
    _, messages, _ = check_one(item, now, load_train, live_late)
    assert messages == []

def test_unsubscribed_journeys_are_dropped():
    items = [{"journeyId": "1", "email": "a@b.com"}, {"journeyId": "2", "email": "C@D.com"}, {"journeyId": "3"}]
    keep, drop = split_unsubscribed(items, {"a@b.com"})
    assert [i["journeyId"] for i in keep] == ["1", "3"] and [i["journeyId"] for i in drop] == ["2"]    