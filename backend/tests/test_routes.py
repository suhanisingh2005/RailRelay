from datetime import datetime

from backend.common.routes import build_timetable, find_routes

ALL = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
READY = datetime(2026, 12, 12, 0, 0)  # a Saturday
ROWS_22222 = [("CNB", None, "21:35", 0, 0), ("PRYJ", "23:55", "23:57", 0, 0), ("BSB", "02:00", None, 1, 0)]


def train(no, rows, days=ALL):
    summary = {"trainNo": no, "seq": 0, "name": f"Train {no}", "type": "Express", "runDays": days}
    stops = []
    for n, (code, arr, dep, a_off, d_off) in enumerate(rows, start=1):
        s = {"trainNo": no, "seq": n, "stationCode": code, "stationName": code.title()}
        if arr:
            s["arrival"], s["arrivalDayOffset"] = arr, a_off
        if dep:
            s["departure"], s["departureDayOffset"] = dep, d_off
        stops.append(s)
    return summary, stops


def timetable(**overrides):
    tt = {
        "11111": train("11111", [("NDLS", None, "16:00", 0, 0), ("CNB", "20:50", "20:55", 0, 0)]),
        "22222": train("22222", ROWS_22222),
        "33333": train("33333", [("CNB", None, "20:58", 0, 0), ("PRYJ", "22:30", None, 0, 0)]),
        "44444": train("44444", [("NDLS", None, "17:00", 0, 0), ("PRYJ", "23:00", "23:02", 0, 0)]),
    }
    tt.update(overrides)
    return tt


def trains_of(option):
    return [leg["train"] for leg in option["legs"]]


def test_direct_and_one_change_are_found_and_ranked():
    out = find_routes(timetable(), "NDLS", "PRYJ", READY)
    assert [o["changes"] for o in out] == [0, 1]
    assert trains_of(out[0]) == ["44444"]
    assert trains_of(out[1]) == ["11111", "22222"]
    assert out[1]["layovers"][0]["minutes"] == 45  # 20:50 to 21:35; 33333 is too tight


def test_ties_on_arrival_are_broken_by_shorter_trip():
    out = find_routes(timetable(), "NDLS", "BSB", READY)
    assert [trains_of(o) for o in out] == [["44444", "22222"], ["11111", "22222"]]
    assert out[0]["duration_min"] == 540 and out[1]["duration_min"] == 600


def test_second_train_not_running_that_day_is_skipped():
    tt = timetable(**{"22222": train("22222", ROWS_22222, ["mon"])})
    assert find_routes(tt, "NDLS", "BSB", READY) == []


def test_layover_over_eight_hours_is_dropped():
    tt = {
        "11111": timetable()["11111"],
        "55555": train("55555", [("CNB", None, "06:00", 0, 0), ("PRYJ", "09:00", None, 0, 0)]),
    }
    assert find_routes(tt, "NDLS", "PRYJ", READY) == []


def test_alternatives_after_a_missed_connection():
    ready = datetime(2026, 12, 12, 21, 10)  # predicted arrival 20:50 plus 20 minutes
    out = find_routes(timetable(), "CNB", "PRYJ", ready)
    assert [o["legs"][0]["train"] for o in out] == ["22222", "33333"]
    assert out[0]["legs"][0]["departure"] == datetime(2026, 12, 12, 21, 35)
    assert out[1]["legs"][0]["departure"] == datetime(2026, 12, 13, 20, 58)


def test_build_timetable_groups_and_skips_orphans():
    items = [
        {"trainNo": "1", "seq": 2, "stationCode": "B"},
        {"trainNo": "1", "seq": 0, "runDays": ALL},
        {"trainNo": "1", "seq": 1, "stationCode": "A"},
        {"trainNo": "2", "seq": 1, "stationCode": "A"},
    ]
    tt = build_timetable(items)
    assert list(tt) == ["1"]
    assert [s["stationCode"] for s in tt["1"][1]] == ["A", "B"]