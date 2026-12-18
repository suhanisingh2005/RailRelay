from datetime import date, datetime

from backend.common.logic import (
    at, runs_on, origin_date_for, find_stop, predict_arrival, connection_status,
    parse_ist, live_delay_at, expected_delay,
)

ARR = datetime(2026, 12, 12, 20, 50)   # 12034 arrives Kanpur
DEP = datetime(2026, 12, 12, 21, 35)   # 12302 leaves Kanpur

LIVE = {"data": {
    "status": "running", "delayMinutes": 8, "lastUpdatedAt": "2026-12-12T22:12:42+05:30",
    "route": [
        {"stationCode": "CNB", "status": "departed", "delayArrival": -5, "provenance": "observed"},
        {"stationCode": "PRYJ", "status": "upcoming", "delayArrival": 15, "provenance": "predicted"},
        {"stationCode": "DDU", "status": "upcoming", "delayArrival": 0, "provenance": "predicted"},
    ],
}}


def test_at_next_day_offset():
    assert at(date(2026, 12, 12), "00:10", 1) == datetime(2026, 12, 13, 0, 10)


def test_runs_on():
    days = ["mon", "tue", "wed", "thu", "sat", "sun"]  # not Friday
    assert runs_on(days, date(2026, 12, 12))       # Saturday
    assert not runs_on(days, date(2026, 12, 11))   # Friday


def test_origin_date_for_overnight_stop():
    assert origin_date_for(date(2026, 12, 13), {"departureDayOffset": 1}) == date(2026, 12, 12)


def test_find_stop():
    stops = [{"stationCode": "CNB"}, {"stationCode": "PRYJ"}]
    assert find_stop(stops, "PRYJ") == {"stationCode": "PRYJ"}
    assert find_stop(stops, "XXX") is None


def test_on_time_is_safe():
    pred, _ = predict_arrival(ARR, 0)
    status, slack = connection_status(pred, DEP)
    assert status == "safe" and slack == 35


def test_small_delay_is_tight():
    pred, _ = predict_arrival(ARR, 30)
    assert connection_status(pred, DEP)[0] == "tight"


def test_big_delay_is_missed():
    pred, _ = predict_arrival(ARR, 40)
    assert connection_status(pred, DEP)[0] == "missed"


def test_negative_delay_never_early():
    pred, delay = predict_arrival(ARR, -5)
    assert pred == ARR and delay == 0


def test_extra_delay_per_stop():
    _, delay = predict_arrival(ARR, 10, extra_per_stop_min=2, stops_left=5)
    assert delay == 20


def test_midnight_crossing_missed():
    arr = datetime(2026, 12, 12, 23, 50)
    dep = datetime(2026, 12, 13, 0, 10)
    pred, _ = predict_arrival(arr, 30)
    assert connection_status(pred, dep)[0] == "missed"

def test_parse_ist():
    assert parse_ist("2026-12-12T21:00:00+05:30") == datetime(2026, 12, 12, 21, 0)


def test_passed_station_uses_observed_and_never_negative():
    assert expected_delay(live_delay_at(LIVE, "CNB")) == 0


def test_upcoming_uses_bigger_predicted():
    assert expected_delay(live_delay_at(LIVE, "PRYJ")) == 15


def test_upcoming_uses_current_if_larger():
    assert expected_delay(live_delay_at(LIVE, "DDU")) == 8


def test_unknown_station_falls_back_to_current_delay():
    assert expected_delay(live_delay_at(LIVE, "XXX")) == 8