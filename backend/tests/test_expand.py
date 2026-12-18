import sys
from datetime import datetime

sys.path.insert(0, "backend")

from backend.common.expand import pick_candidates  # noqa: E402
from routes_api import app as routes_app  # noqa: E402

ALL = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
READY = datetime(2026, 12, 12, 0, 0)  # a Saturday


def entry(no, dep, days, day=1):
    return {"train": {"number": no, "runDays": days},
            "from": {"code": "JP", "departure": dep, "day": day}}


RAW = {"success": True, "data": {"trains": [
    entry("11111", "06:00", ALL),
    entry("22222", "05:00", ALL),
    entry("33333", "07:00", ["mon"]),   # does not run that Saturday
    entry("44444", "23:30", ALL),
    entry("12345", "08:00", ALL),
    entry("abc", "09:00", ALL),         # not a 5-digit train number
]}}


def test_picks_soonest_trains_we_do_not_have():
    assert pick_candidates(RAW, READY, 24, {"12345"}, 3) == ["22222", "11111", "44444"]
    assert pick_candidates(RAW, READY, 24, {"12345"}, 2) == ["22222", "11111"]


def test_day_offset_is_respected():
    raw = {"data": {"trains": [entry("55555", "01:00", ALL, day=2)]}}
    assert pick_candidates(raw, READY, 24, set(), 5) == ["55555"]


def test_expand_stores_new_trains_and_updates_the_timetable(monkeypatch):
    saved, tt = [], {}
    monkeypatch.setattr(routes_app, "get_between", lambda f, t: RAW)
    monkeypatch.setattr(routes_app, "fetch_many", lambda nums: ({n: {"fake": n} for n in nums}, False))
    monkeypatch.setattr(routes_app, "convert_train", lambda raw: [
        {"trainNo": raw["fake"], "seq": 0, "runDays": ALL},
        {"trainNo": raw["fake"], "seq": 1, "stationCode": "JP"},
    ])
    monkeypatch.setattr(routes_app, "save_train", lambda t, items: saved.extend(items))
    monkeypatch.setattr(routes_app, "table", lambda name: None)
    added, note = routes_app.expand("JP", "AGC", READY, tt)
    assert added == 4 and note is None
    assert sorted(tt) == ["11111", "12345", "22222", "44444"]
    assert len(saved) == 8