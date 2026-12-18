from datetime import datetime, timedelta

from backend.common.alerts import arrival_message, boarding_message, connection_message, decide_alerts


def conn(status, slack=10):
    return {
        "ok": True, "station": "CNB", "status": status, "slack_min": slack,
        "from_train": "11111", "to_train": "22222",
        "predicted_arrival": datetime(2026, 12, 12, 21, 0),
        "next_departure": datetime(2026, 12, 12, 21, 35),
    }


def leg(delay, live=True):
    sched = datetime(2026, 12, 12, 16, 0)
    arr = datetime(2026, 12, 12, 20, 50)
    return {
        "ok": True, "live": live, "live_status": "running",
        "boarding_delay": delay, "arrival_delay": delay,
        "train": "11111", "name": "Test Express", "from": "NDLS", "to": "PRYJ",
        "scheduled_departure": sched, "predicted_departure": sched + timedelta(minutes=delay),
        "scheduled_arrival": arr, "predicted_arrival": arr + timedelta(minutes=delay),
    }


def result(delay=0, status="safe", live=True):
    return {"legs": [leg(delay, live)], "connections": [conn(status)]}


def plain(delay, live=True):
    return {"legs": [leg(delay, live)], "connections": []}


LEFT = datetime(2026, 12, 12, 18, 0)   # the train has already left
BEFORE = datetime(2026, 12, 12, 10, 0)  # the train has not left yet


def test_all_safe_sends_nothing():
    msgs, _ = decide_alerts(result())
    assert msgs == []


def test_worsening_alerts_once_then_stays_quiet():
    msgs, state = decide_alerts(result(status="tight"))
    assert len(msgs) == 1 and "TIGHT" in msgs[0]
    msgs, state = decide_alerts(result(status="tight"), state)
    assert msgs == []


def test_tight_then_missed_alerts_again():
    _, state = decide_alerts(result(status="tight"))
    msgs, _ = decide_alerts(result(status="missed"), state)
    assert len(msgs) == 1 and "MISSED" in msgs[0]


def test_improvement_is_silent_then_worsening_alerts_again():
    _, state = decide_alerts(result(status="missed"))
    msgs, state = decide_alerts(result(status="safe"), state)
    assert msgs == []
    msgs, _ = decide_alerts(result(status="tight"), state)
    assert len(msgs) == 1


def test_boarding_delay_steps():
    msgs, state = decide_alerts(result(delay=20))
    assert msgs == []
    msgs, state = decide_alerts(result(delay=35), state)
    assert len(msgs) == 1 and "35 min late" in msgs[0]
    msgs, state = decide_alerts(result(delay=50), state)
    assert msgs == []
    msgs, state = decide_alerts(result(delay=70), state)
    assert len(msgs) == 1


def test_no_alerts_without_live_data():
    msgs, _ = decide_alerts(result(delay=90, live=False))
    assert msgs == []


def test_after_departure_only_the_arrival_alert_can_fire():
    msgs, _ = decide_alerts(plain(40), None, now=LEFT)
    assert len(msgs) == 1 and "expected to reach PRYJ about 40 min late" in msgs[0]


def test_arrival_alert_repeats_every_further_30_minutes():
    state = None
    for delay, expected in ((20, 0), (35, 1), (50, 0), (70, 1), (10, 0), (45, 1)):
        msgs, state = decide_alerts(plain(delay), state, now=LEFT)
        assert len(msgs) == expected, delay


def test_one_email_covers_departure_and_arrival_before_the_train_leaves():
    msgs, state = decide_alerts(plain(40), None, now=BEFORE)
    assert len(msgs) == 1 and "may not need to rush" in msgs[0]
    assert state["arrival_delay"] == 40
    msgs, _ = decide_alerts(plain(55), state, now=BEFORE)
    assert msgs == []


def test_connection_message_names_the_late_train():
    c = conn("missed")
    c.update(from_live=True, from_delay=90)
    assert "running about 90 min late" in connection_message(c)


def test_connection_message_mentions_half_credit():
    c = conn("tight")
    c.update(next_train_delay=30)
    assert "only half of that is counted" in connection_message(c)


def test_connection_alert_includes_options_link():
    msgs, _ = decide_alerts(result(status="missed"), None, app_url="https://app.example.com/")
    assert "https://app.example.com/?from=CNB&to=PRYJ&after=" in msgs[0]


def test_no_link_without_app_url():
    msgs, _ = decide_alerts(result(status="missed"), None)
    assert "http" not in msgs[0]


def test_alerts_carry_a_stop_link():
    msgs, _ = decide_alerts(result(status="missed"), None,
                            app_url="https://app.example.com/", journey_id="abc123def456")
    assert "https://app.example.com/?stop=abc123def456" in msgs[0]
    msgs, _ = decide_alerts(result(delay=40), None,
                            app_url="https://app.example.com", journey_id="abc123def456")
    assert "?stop=abc123def456" in msgs[0]


def test_not_started_trains_are_worded_as_estimates():
    l = leg(40)
    l["live_status"] = "not-started"
    assert "hasn’t started yet" in boarding_message(l)
    assert "hasn’t started yet" in arrival_message(l)
    c = conn("missed")
    c.update(from_live=True, from_delay=40, from_status="not-started")
    assert "estimates about 40 min" in connection_message(c)