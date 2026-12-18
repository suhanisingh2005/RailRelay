import json
import os
import re
import time
import traceback
import urllib.error
from datetime import datetime, timedelta

from common.budget import BudgetExceeded
from common.loaders import IST, table
from common.railradar import fetch_seats
from common.seats import IRCTC_URL, VALID_CLASSES, pick_class, summarize
from common.store import is_valid_train_no, load_train_from_db
from common.web import response

STATION = re.compile(r"^[A-Z0-9]{2,6}$")
CACHE_SECONDS = 1800
DENIED_KEY = "seats-denied"
DENIED_SECONDS = 6 * 3600


def unknown(cls, reason):
    return {"kind": "unknown", "label": "CHECK ON IRCTC", "class": cls,
            "url": IRCTC_URL, "reason": reason}


def handler(event, context):
    q = event.get("queryStringParameters") or {}
    train = str(q.get("train", ""))
    frm = str(q.get("from", "")).upper()
    to = str(q.get("to", "")).upper()
    day = str(q.get("date", ""))
    wanted = str(q.get("class", "3A")).upper()
    if (not is_valid_train_no(train) or not STATION.match(frm)
            or not STATION.match(to) or wanted not in VALID_CLASSES):
        return response(400, {"error": "bad request"})
    if os.environ.get("SEAT_COUNTS", "OFF").upper() != "ON":
        return response(200, unknown(wanted, "seat counts need a paid RailRadar plan"))
    try:
        d = datetime.strptime(day, "%Y-%m-%d").date()
    except ValueError:
        return response(400, {"error": "date must be YYYY-MM-DD"})
    today = datetime.now(IST).date()
    if not today <= d <= today + timedelta(days=60):
        return response(200, unknown(wanted, "date is outside the booking window"))

    summary = None
    try:
        rows = load_train_from_db(table("SCHEDULE_TABLE"), train)
        summary = rows[0] if rows else None
    except Exception:
        print(traceback.format_exc())
    cls = pick_class((summary or {}).get("classes"), wanted)

    meta, now = table("META_TABLE"), int(time.time())
    key = f"seats#{train}#{frm}#{to}#{day}#{cls}#GN"
    try:
        denied = meta.get_item(Key={"pk": DENIED_KEY}).get("Item")
        if denied and int(denied["until"]) > now:
            return response(200, unknown(cls, denied.get("reason", "seat service unavailable")))
        row = meta.get_item(Key={"pk": key}).get("Item")
        if row and int(row["until"]) > now:
            raw = json.loads(row["payload"])
        else:
            raw = fetch_seats(train, frm, to, day, cls)
            if isinstance(raw, dict) and raw.get("success"):
                meta.put_item(Item={"pk": key, "payload": json.dumps(raw),
                                    "until": now + CACHE_SECONDS, "ttl": now + 86400})
    except BudgetExceeded:
        return response(200, unknown(cls, "monthly data allowance used up"))
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read().decode("utf-8", "replace")[:300]
        except Exception:
            pass
        print("seat service error", e.code, body)
        if e.code in (401, 403):
            reason = ("seat counts need a paid RailRadar plan" if "PLAN_UPGRADE_REQUIRED" in body
                      else f"the seat service refused this API key ({e.code})")            
            try:
                meta.put_item(Item={"pk": DENIED_KEY, "reason": reason,
                                    "until": now + DENIED_SECONDS, "ttl": now + 2 * DENIED_SECONDS})
            except Exception:
                print(traceback.format_exc())
            return response(200, unknown(cls, reason))
        return response(200, unknown(cls, f"seat service error {e.code}"))
    except Exception as e:
        print(traceback.format_exc())
        return response(200, unknown(cls, f"could not reach the seat service ({type(e).__name__})"))

    if raw is None:
        return response(200, unknown(cls, "seat service does not know this train"))
    out = summarize(raw, day)
    if out["kind"] == "unknown":
        err = (raw.get("error") or {}).get("message") if isinstance(raw, dict) else None
        out["reason"] = str(err)[:80] if err else "no seat data for this date"
    out.update({"class": cls, "url": IRCTC_URL})
    return response(200, out)