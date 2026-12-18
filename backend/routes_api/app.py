import json
import re
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta
from datetime import time as day_time

from common.budget import BudgetExceeded
from common.converter import convert_train
from common.expand import pick_candidates
from common.journey import jsonable
from common.loaders import IST, load_timetable, table
from common.logic import BUFFER_MIN
from common.railradar import fetch_between, fetch_train
from common.routes import build_timetable, find_routes
from common.store import save_train
from common.web import response

STATION = re.compile(r"^[A-Z0-9]{2,6}$")
MIN_DIRECT = 3
MAX_NEW_TRAINS = 6
BETWEEN_CACHE_SECONDS = 24 * 3600


def parse_request(body, now):
    frm = str(body.get("from", "")).strip().upper()
    to = str(body.get("to", "")).strip().upper()
    if not STATION.match(frm) or not STATION.match(to):
        raise ValueError("enter station codes such as NDLS or CNB")
    if frm == to:
        raise ValueError("choose two different stations")
    today = now.date()
    if body.get("after"):
        try:
            after = datetime.fromisoformat(str(body["after"])).replace(tzinfo=None)
        except ValueError:
            raise ValueError("bad time")
        if abs((after.date() - today).days) > 31:
            raise ValueError("time is out of range")
        return frm, to, after + timedelta(minutes=BUFFER_MIN)
    try:
        d = date.fromisoformat(str(body.get("date", "")))
    except ValueError:
        raise ValueError("choose a journey date")
    if not today <= d <= today + timedelta(days=30):
        raise ValueError("date must be today or within the next 30 days")
    return frm, to, max(datetime.combine(d, day_time.min), now)


def get_between(frm, to):
    meta = table("META_TABLE")
    key = f"between#{frm}#{to}"
    now = int(time.time())
    row = meta.get_item(Key={"pk": key}).get("Item")
    if row and int(row["until"]) > now:
        return json.loads(row["payload"])
    raw = fetch_between(frm, to, 10)
    if isinstance(raw, dict) and raw.get("success"):
        meta.put_item(Item={"pk": key, "payload": json.dumps(raw),
                            "until": now + BETWEEN_CACHE_SECONDS, "ttl": now + 3 * 86400})
    return raw


def fetch_many(numbers):
    out, budget_hit = {}, False
    with ThreadPoolExecutor(max_workers=MAX_NEW_TRAINS) as pool:
        futures = {pool.submit(fetch_train, n, 10): n for n in numbers}
        for f in as_completed(futures):
            n = futures[f]
            try:
                raw = f.result()
            except BudgetExceeded:
                budget_hit = True
                continue
            except Exception as e:
                print("train fetch failed", n, repr(e))
                continue
            if isinstance(raw, dict) and raw.get("success"):
                out[n] = raw
    return out, budget_hit


def expand(frm, to, ready, timetable):
    """Load trains running between two stations into the timetable. Returns (added, note)."""
    raw = get_between(frm, to)
    if raw is None:
        return 0, "RailRadar does not know a direct train between these stations."
    numbers = pick_candidates(raw, ready, 24, set(timetable), MAX_NEW_TRAINS)
    if not numbers:
        return 0, None
    fetched, budget_hit = fetch_many(numbers)
    store, new_items = table("SCHEDULE_TABLE"), []
    for raw_train in fetched.values():
        items = convert_train(raw_train)
        save_train(store, items)
        new_items.extend(items)
    timetable.update(build_timetable(new_items))
    note = None
    if budget_hit:
        note = "This demo's monthly data allowance ran out while loading trains, so some are missing."
    elif len(fetched) < len(numbers):
        note = "Some trains could not be loaded right now, so the list may be incomplete."
    return len(fetched), note


def handler(event, context):
    try:
        body = json.loads(event.get("body") or "{}")
        if not isinstance(body, dict):
            raise ValueError("send a JSON object")
        now = datetime.now(IST).replace(tzinfo=None)
        frm, to, ready = parse_request(body, now)
    except ValueError as e:
        return response(400, {"error": str(e)})
    try:
        timetable = load_timetable()
        options = find_routes(timetable, frm, to, ready)
        added, note = 0, None
        if sum(1 for o in options if o["changes"] == 0) < MIN_DIRECT:
            try:
                added, note = expand(frm, to, ready, timetable)
            except BudgetExceeded:
                note = "This demo's monthly data allowance is used up, so only stored trains were searched."
            except Exception:
                print(traceback.format_exc())
                note = "Could not look up more trains right now, so only stored trains were searched."
            if added:
                options = find_routes(timetable, frm, to, ready)
    except Exception:
        print(traceback.format_exc())
        return response(500, {"error": "could not search routes right now"})
    return response(200, {"options": jsonable(options), "trains_searched": len(timetable),
                          "added": added, "note": note})