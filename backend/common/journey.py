from datetime import date, datetime, timedelta
NEXT_TRAIN_CREDIT = 0.5 #to make the app warning heavy and avoid false safety based of delay of next trains

from .logic import (
    BUFFER_MIN, connection_status, expected_delay, find_stop, live_delay_at,
    origin_date_for, predict_arrival, runs_on,
    scheduled_arrival, scheduled_departure,
)


def evaluate_leg(summary, stops, frm, to, boarding_date, live=None):
    board = find_stop(stops, frm)
    alight = find_stop(stops, to)
    if board is None or alight is None:
        return {"ok": False, "error": "station is not on this train's route"}
    if int(board["seq"]) >= int(alight["seq"]):
        return {"ok": False, "error": "boarding station must come before the exit station"}

    origin = origin_date_for(boarding_date, board)
    sched_dep = scheduled_departure(stops, frm, origin)
    sched_arr = scheduled_arrival(stops, to, origin)

    live_ok = bool(live) and live.get("success") and \
        live["data"].get("startDate") == origin.isoformat()
    boarding_delay = arrival_delay = 0
    delay_basis = None
    if live_ok:
        board_info = live_delay_at(live, frm)
        arrive_info = live_delay_at(live, to)
        boarding_delay = expected_delay(board_info)
        arrival_delay = expected_delay(arrive_info)
        running = live["data"].get("status") == "running"
        delay_basis = "observed" if running and arrive_info["provenance"] == "observed" else "estimate"

    pred_arr, _ = predict_arrival(sched_arr, arrival_delay)
    return {
        "ok": True,
        "train": summary["trainNo"],
        "name": summary.get("name"),
        "from": frm,
        "to": to,
        "runs": runs_on(summary["runDays"], origin),
        "origin_date": origin.isoformat(),
        "scheduled_departure": sched_dep,
        "scheduled_arrival": sched_arr,
        "live": bool(live_ok),
        "live_status": live["data"].get("status") if live_ok else None,
        "live_updated": live["data"].get("lastUpdatedAt") if live_ok else None,
        "delay_basis": delay_basis,
        "boarding_delay": boarding_delay,
        "arrival_delay": arrival_delay,
        "predicted_departure": sched_dep + timedelta(minutes=boarding_delay),
        "predicted_arrival": pred_arr,
    }

def _evaluate(summary, stops, leg, boarding_date, load_live):
    board = find_stop(stops, leg["from"])
    live = None
    if board is not None:
        origin = origin_date_for(boarding_date, board)
        live = load_live(leg["train"], origin)
    return evaluate_leg(summary, stops, leg["from"], leg["to"], boarding_date, live)


def evaluate_journey(legs, travel_date, load_train, load_live):
    results = []
    for i, leg in enumerate(legs):
        loaded = load_train(leg["train"])
        if not loaded:
            results.append({"ok": False, "train": leg["train"], "error": "train not found"})
            break
        summary, stops = loaded[0], loaded[1:]
        boarding_date = travel_date if i == 0 else results[-1]["scheduled_arrival"].date()
        res = _evaluate(summary, stops, leg, boarding_date, load_live)
        if i > 0 and res["ok"] and res["scheduled_departure"] < results[-1]["scheduled_arrival"]:
            res = _evaluate(summary, stops, leg, boarding_date + timedelta(days=1), load_live)
        results.append(res)
        if not res["ok"]:
            break

    connections = []
    for idx, (prev, nxt) in enumerate(zip(results, results[1:]), start=1):
        if not (prev["ok"] and nxt["ok"]):
            continue
        buffer_min = BUFFER_MIN
        if prev["to"] != nxt["from"]:
            transfer = legs[idx].get("transfer")
            if not transfer:
                connections.append({
                    "ok": False,
                    "error": f"Enter the travel time between {prev['to']} and {nxt['from']} to check this change.",
                })
                continue
            buffer_min = int(transfer)
        credit = nxt["boarding_delay"] * NEXT_TRAIN_CREDIT
        next_dep = nxt["scheduled_departure"] + timedelta(minutes=credit)
        status, slack = connection_status(prev["predicted_arrival"], next_dep, buffer_min)
        connections.append({
            "ok": True,
            "station": prev["to"],
            "to_station": nxt["from"],
            "buffer_min": buffer_min,
            "status": status,
            "slack_min": round(slack),
            "next_train_delay": nxt["boarding_delay"],
            "next_train_credit": credit,
            "from_train": prev["train"],
            "to_train": nxt["train"],
            "from_delay": prev["arrival_delay"],
            "from_live": prev["live"],
            "from_status": prev.get("live_status"),
            "predicted_arrival": prev["predicted_arrival"],
            "next_departure": next_dep,
        })
    return {"legs": results, "connections": connections}


def jsonable(x): 
    if isinstance(x, (datetime, date)):
        return x.isoformat()
    if isinstance(x, dict):
        return {k: jsonable(v) for k, v in x.items()}
    if isinstance(x, list):
        return [jsonable(v) for v in x]
    return x