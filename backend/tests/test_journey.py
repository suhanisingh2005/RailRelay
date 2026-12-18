from datetime import date

from backend.common.journey import evaluate_journey

ALL = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
SAT = date(2026, 12, 12)  # a Saturday


def stop(code, seq, arr=None, dep=None, arr_off=0, dep_off=0):
    s = {"stationCode": code, "seq": seq}
    if arr:
        s["arrival"], s["arrivalDayOffset"] = arr, arr_off
    if dep:
        s["departure"], s["departureDayOffset"] = dep, dep_off
    return s


def summary(no, days=ALL):
    return {"trainNo": no, "seq": 0, "name": "Train " + no, "runDays": days}


TRAINS = {
    "11111": [summary("11111"), stop("NDLS", 1, dep="16:00"), stop("CNB", 2, arr="20:50", dep="20:55")],
    "22222": [summary("22222"), stop("CNB", 1, dep="21:35"), stop("PRYJ", 2, arr="23:55")],
    "33333": [summary("33333"), stop("CNB", 1, dep="06:00"), stop("PRYJ", 2, arr="09:00")],
    "44444": [summary("44444", ["mon"]), stop("NDLS", 1, dep="16:00"), stop("CNB", 2, arr="20:50")],
    "55555": [summary("55555"), stop("CPA", 1, dep="22:00"), stop("PRYJ", 2, arr="23:59")],    
}


def load_train(no):
    return TRAINS.get(no)


def live_for(delay, start="2026-12-12"):
    return {"success": True, "data": {
        "startDate": start, "status": "running", "delayMinutes": delay, "route": []}}


def no_live(no, origin):
    return None


LEGS = [{"train": "11111", "from": "NDLS", "to": "CNB"},
        {"train": "22222", "from": "CNB", "to": "PRYJ"}]


def test_on_time_connection_is_safe():
    out = evaluate_journey(LEGS, SAT, load_train, no_live)
    c = out["connections"][0]
    assert c["status"] == "safe" and c["slack_min"] == 35


def test_late_first_train_misses_connection():
    live = lambda no, origin: live_for(40) if no == "11111" else None
    out = evaluate_journey(LEGS, SAT, load_train, live)
    assert out["connections"][0]["status"] == "missed"


def test_next_trains_delay_gets_half_credit():
    # arrival 21:35; 22222 is due 21:35 and predicted 30 min late, so only 15 are counted
    live = lambda no, origin: live_for(45 if no == "11111" else 30)
    c = evaluate_journey(LEGS, SAT, load_train, live)["connections"][0]
    assert c["status"] == "tight" and c["slack_min"] == 5
    assert c["next_train_delay"] == 30 and c["next_train_credit"] == 15




def test_live_for_another_date_is_ignored():
    live = lambda no, origin: live_for(30, start="2026-12-11")
    out = evaluate_journey(LEGS, SAT, load_train, live)
    assert out["legs"][0]["live"] is False
    assert out["connections"][0]["status"] == "safe"


def test_next_train_next_day_is_an_overnight_wait():
    legs = [LEGS[0], {"train": "33333", "from": "CNB", "to": "PRYJ"}]
    out = evaluate_journey(legs, SAT, load_train, no_live)
    assert out["legs"][1]["origin_date"] == "2026-12-13"
    assert out["connections"][0]["slack_min"] ==540


def test_wrong_station_order_is_rejected():
    legs = [{"train": "11111", "from": "CNB", "to": "NDLS"}]
    out = evaluate_journey(legs, SAT, load_train, no_live)
    assert out["legs"][0]["ok"] is False and "before" in out["legs"][0]["error"]


def test_unknown_train_is_reported():
    out = evaluate_journey([{"train": "99999", "from": "A", "to": "B"}], SAT, load_train, no_live)
    assert out["legs"][0]["ok"] is False


def test_train_not_running_that_day():
    legs = [{"train": "44444", "from": "NDLS", "to": "CNB"}]
    out = evaluate_journey(legs, SAT, load_train, no_live)
    assert out["legs"][0]["ok"] is True and out["legs"][0]["runs"] is False

def test_live_status_is_reported():
    live = lambda no, origin: live_for(5) if no == "11111" else None
    out = evaluate_journey(LEGS, SAT, load_train, live)
    assert out["legs"][0]["live_status"] == "running"
    assert out["legs"][1]["live_status"] is None    


def test_late_first_train_is_named_in_the_connection():
    live = lambda no, origin: live_for(90) if no == "11111" else None
    out = evaluate_journey(LEGS, SAT, load_train, live)
    c = out["connections"][0]
    assert c["status"] == "missed" and c["from_delay"] == 90 and c["from_live"] is True


def hop(transfer=None):
    leg2 = {"train": "55555", "from": "CPA", "to": "PRYJ"}
    if transfer is not None:
        leg2["transfer"] = transfer
    return [LEGS[0], leg2]


def test_different_stations_need_a_travel_time():
    out = evaluate_journey(hop(), SAT, load_train, no_live)
    c = out["connections"][0]
    assert c["ok"] is False and "travel time" in c["error"]


def test_travel_time_replaces_the_change_buffer():
    for transfer, status in ((30, "safe"), (60, "tight"), (90, "missed")):
        c = evaluate_journey(hop(transfer), SAT, load_train, no_live)["connections"][0]
        assert c["status"] == status and c["buffer_min"] == transfer
        assert c["station"] == "CNB" and c["to_station"] == "CPA"   

def test_not_started_train_delay_is_labelled_an_estimate():
    def live(no, origin):
        if no != "11111":
            return None
        return {"success": True, "data": {"startDate": "2026-12-12", "status": "not-started",
                                          "delayMinutes": 22, "route": []}}
    out = evaluate_journey(LEGS, SAT, load_train, live)
    assert out["legs"][0]["live_status"] == "not-started" and out["legs"][0]["delay_basis"] == "estimate"
    assert out["connections"][0]["from_status"] == "not-started"        
