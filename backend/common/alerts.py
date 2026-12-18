from urllib.parse import urlencode

from .logic import BUFFER_MIN

SEVERITY = {"safe": 0, "tight": 1, "missed": 2}
BOARDING_DELAY_STEP = 30  # minutes
ARRIVAL_DELAY_STEP = 30   # minutes


def _base(app_url):
    base = (app_url or "").rstrip("/")
    return base if base.startswith(("http://", "https://")) else None


def stop_link(app_url, journey_id):
    base = _base(app_url)
    if not base or not journey_id:
        return None
    return f"{base}/?{urlencode({'stop': journey_id})}"


def options_link(app_url, station, destination, after):
    base = _base(app_url)
    if not base or not destination:
        return None
    query = urlencode({"from": station, "to": destination,
                       "after": after.strftime("%Y-%m-%dT%H:%M:%S")})
    return f"{base}/?{query}"


def with_stop_link(text, app_url, journey_id):
    link = stop_link(app_url, journey_id)
    return f"{text}\n\nStop tracking this journey: {link}" if link else text


def boarding_message(leg):
    d = int(leg["boarding_delay"])
    name = leg.get("name") or leg["train"]
    if leg.get("live_status", "running") == "running":
        lead = f"Heads up: {name} ({leg['train']}) is running about {d} min late."
    else:
        lead = (f"Heads up: {name} ({leg['train']}) hasn’t started yet, but RailRadar estimates it "
                f"will leave about {d} min late.")
    return (
        f"{lead} It was due to leave {leg['from']} at {leg['scheduled_departure']:%H:%M}; "
        f"now expected around {leg['predicted_departure']:%H:%M}. You may not need to rush to the station."
    )


def arrival_message(leg):
    d = int(leg["arrival_delay"])
    name = leg.get("name") or leg["train"]
    if leg.get("live_status", "running") == "running":
        lead = f"Heads up: {name} ({leg['train']}) is expected to reach {leg['to']} about {d} min late."
    else:
        lead = (f"Heads up: {name} ({leg['train']}) hasn’t started yet, but RailRadar estimates it "
                f"will reach {leg['to']} about {d} min late.")
    return (
        f"{lead} It was due at {leg['scheduled_arrival']:%H:%M}; "
        f"now expected around {leg['predicted_arrival']:%H:%M}."
    )


def connection_message(c, link=None):
    a, b = c["station"], c.get("to_station") or c["station"]
    same = a == b
    where = f"at {a}" if same else f"from {a} to {b}"
    need = c.get("buffer_min", BUFFER_MIN)
    late = ""
    if c.get("from_live") and c.get("from_delay", 0) > 0:
        d = int(c["from_delay"])
        if c.get("from_status", "running") == "running":
            late = f" {c['from_train']} is running about {d} min late."
        else:
            late = f" {c['from_train']} hasn’t started yet; RailRadar estimates about {d} min of delay."
    if c.get("next_train_delay", 0) > 0:
        late += (f" {c['to_train']} is also running late (about {int(c['next_train_delay'])} min), "
                 "but only half of that is counted.")
    more = f" See other routes: {link}" if link else ""
    if c["status"] == "missed":
        why = "to change trains" if same else f"to get from {a} to {b}"
        return (
            f"Connection {where} looks MISSED.{late} {c['from_train']} is expected at "
            f"{c['predicted_arrival']:%H:%M}, but {c['to_train']} leaves at "
            f"{c['next_departure']:%H:%M} (you need {need} min {why}).{more}"
        )
    kind = "change" if same else "travel"
    return (
        f"Connection {where} is TIGHT: only {c['slack_min']} min to spare after the "
        f"{need}-min {kind} time.{late} {c['from_train']} is expected at "
        f"{c['predicted_arrival']:%H:%M}, {c['to_train']} leaves at {c['next_departure']:%H:%M}.{more}"
    )


def decide_alerts(result, state=None, now=None, app_url="", journey_id=""):
    state = state or {}
    messages = []
    conn_state = dict(state.get("connections", {}))
    boarding_delay = int(state.get("boarding_delay", 0))
    arrival_delay = int(state.get("arrival_delay", 0))

    legs = result.get("legs", [])
    first = legs[0] if legs else None
    last = legs[-1] if legs else None
    final_to = next((l.get("to") for l in reversed(legs) if l.get("ok") and l.get("to")), None)

    boarding_sent = False
    if first and first.get("ok") and first.get("live"):
        still_ahead = now is None or first["predicted_departure"] > now
        d = int(first["boarding_delay"])
        if still_ahead and d >= BOARDING_DELAY_STEP and d >= boarding_delay + BOARDING_DELAY_STEP:
            messages.append(with_stop_link(boarding_message(first), app_url, journey_id))
            boarding_delay = d
            boarding_sent = True
        elif d < boarding_delay:
            boarding_delay = d  # recovered, so a later worsening can alert again

    for c in result.get("connections", []):
        if not c.get("ok"):
            continue
        station = c["station"]
        previous = SEVERITY[conn_state.get(station, "safe")]
        if SEVERITY[c["status"]] > previous:
            link = options_link(app_url, station, final_to, c["predicted_arrival"])
            messages.append(with_stop_link(connection_message(c, link), app_url, journey_id))
        conn_state[station] = c["status"]

    if last and last.get("ok") and last.get("live"):
        d = int(last["arrival_delay"])
        if d >= ARRIVAL_DELAY_STEP and d >= arrival_delay + ARRIVAL_DELAY_STEP:
            if not (boarding_sent and last is first):  # the departure email already told them
                messages.append(with_stop_link(arrival_message(last), app_url, journey_id))
            arrival_delay = d
        elif d < arrival_delay:
            arrival_delay = d

    return messages, {"connections": conn_state, "boarding_delay": boarding_delay,
                      "arrival_delay": arrival_delay}