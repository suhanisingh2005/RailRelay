from datetime import timedelta

from .logic import BUFFER_MIN, at, runs_on

MAX_LAYOVER_MIN = 8 * 60


def build_timetable(items):
    by_train = {}
    for it in items:
        by_train.setdefault(it["trainNo"], []).append(it)
    out = {}
    for no, rows in by_train.items():
        rows.sort(key=lambda r: int(r["seq"]))
        if int(rows[0]["seq"]) != 0:
            continue
        out[no] = (rows[0], rows[1:])
    return out


def _origin_dates(center):
    base = center.date()
    return [base + timedelta(days=d) for d in range(-5, 2)]


def _dep(stop, origin):
    return at(origin, stop["departure"], stop["departureDayOffset"]) if stop.get("departure") else None


def _arr(stop, origin):
    return at(origin, stop["arrival"], stop["arrivalDayOffset"]) if stop.get("arrival") else None


def _leg(no, summary, stops, i, j, dep, arr):
    return {
        "train": no, "name": summary.get("name"), "type": summary.get("type"),
        "from": stops[i]["stationCode"], "from_name": stops[i].get("stationName"),
        "to": stops[j]["stationCode"], "to_name": stops[j].get("stationName"),
        "departure": dep, "arrival": arr,
    }


def _option(legs):
    dep, arr = legs[0]["departure"], legs[-1]["arrival"]
    layovers = [
        {"station": a["to"], "name": a["to_name"],
         "minutes": int((b["departure"] - a["arrival"]).total_seconds() // 60)}
        for a, b in zip(legs, legs[1:])
    ]
    return {
        "legs": legs, "departure": dep, "arrival": arr,
        "duration_min": int((arr - dep).total_seconds() // 60),
        "changes": len(legs) - 1, "layovers": layovers,
    }


def find_routes(timetable, frm, to, ready, horizon_hours=24,
                buffer_min=BUFFER_MIN, max_results=6):
    window_end = ready + timedelta(hours=horizon_hours)
    codes_of = {no: [s["stationCode"] for s in stops] for no, (_, stops) in timetable.items()}
    best = {}

    def keep(key, opt):
        cur = best.get(key)
        if cur is None or (opt["arrival"], opt["duration_min"]) < (cur["arrival"], cur["duration_min"]):
            best[key] = opt

    for no1, (sum1, stops1) in timetable.items():
        codes1 = codes_of[no1]
        if frm not in codes1:
            continue
        i = codes1.index(frm)
        if not stops1[i].get("departure"):
            continue
        for origin1 in _origin_dates(ready):
            if not runs_on(sum1["runDays"], origin1):
                continue
            dep1 = _dep(stops1[i], origin1)
            if not ready <= dep1 <= window_end:
                continue
            if to in codes1[i + 1:]:
                j = codes1.index(to, i + 1)
                arr1 = _arr(stops1[j], origin1)
                if arr1:
                    keep((no1, dep1.isoformat()), _option([_leg(no1, sum1, stops1, i, j, dep1, arr1)]))
                continue  # a train that reaches the destination beats changing off it
            for j in range(i + 1, len(stops1)):
                arr_x = _arr(stops1[j], origin1)
                if arr_x is None:
                    continue
                x = codes1[j]
                earliest = arr_x + timedelta(minutes=buffer_min)
                for no2, (sum2, stops2) in timetable.items():
                    if no2 == no1:
                        continue
                    codes2 = codes_of[no2]
                    if x not in codes2 or to not in codes2:
                        continue
                    k, m = codes2.index(x), codes2.index(to)
                    if m <= k or not stops2[k].get("departure") or not stops2[m].get("arrival"):
                        continue
                    if frm in codes2[:k]:
                        continue  # you could simply board this train at the start
                    pick = None
                    for origin2 in _origin_dates(arr_x):
                        if not runs_on(sum2["runDays"], origin2):
                            continue
                        dep2 = _dep(stops2[k], origin2)
                        if dep2 < earliest or (dep2 - arr_x).total_seconds() / 60 > MAX_LAYOVER_MIN:
                            continue
                        if pick is None or dep2 < pick[0]:
                            pick = (dep2, _arr(stops2[m], origin2))
                    if pick:
                        legs = [_leg(no1, sum1, stops1, i, j, dep1, arr_x),
                                _leg(no2, sum2, stops2, k, m, pick[0], pick[1])]
                        keep((no1, no2, dep1.isoformat()), _option(legs))

    options = sorted(best.values(), key=lambda o: (o["arrival"], o["duration_min"], o["changes"]))
    return options[:max_results]