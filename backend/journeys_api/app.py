import json
import os
import re
import time
import traceback
from datetime import datetime, timedelta

import boto3

from common.budget import BudgetExceeded, try_cooldown
from common.codes import check_code, new_code, store_code
from common.emails import normalize, subscription_status
from common.journey import evaluate_journey
from common.journeys import (
    build_summary, make_item, plan_key, public_view, scan_all, still_tracking, to_plain,
)
from common.loaders import IST, load_train, table
from common.session import check_session, new_session
from common.store import to_dynamo
from common.validate import parse_plan
from common.web import response

ID_RE = re.compile(r"^[0-9a-f]{12}$")
FMT = "%Y-%m-%dT%H:%M:%S"
NEEDS_CODE = {"error": "Enter the code we email you first.", "needsCode": True}


def sns_client():
    return boto3.client("sns")


def no_live(train_no, origin_date):
    return None


def now_ist():
    return datetime.now(IST).replace(tzinfo=None)


def active_for(email, now):
    return [i for i in map(to_plain, scan_all(table("JOURNEY_TABLE")))
            if str(i.get("email", "")).lower() == email and still_tracking(i, now)]


def create(event):
    try:
        body = json.loads(event.get("body") or "{}")
        travel_date, legs = parse_plan(body)
    except ValueError as e:
        return response(400, {"error": str(e)})
    email = normalize(body.get("email"))
    if not email:
        return response(400, {"error": "enter a valid email address"})
    if not check_session(table("META_TABLE"), email, body.get("token"), int(time.time())):
        return response(403, NEEDS_CODE)
    if subscription_status(sns_client(), os.environ["TOPIC_ARN"], email) != "confirmed":
        return response(403, {"error": "confirm the subscription email from AWS first"})

    now = now_ist()
    today = now.date()
    if not today - timedelta(days=1) <= travel_date <= today + timedelta(days=30):
        return response(400, {"error": "date must be within the next 30 days"})

    try:
        plan = evaluate_journey(legs, travel_date, load_train, no_live)
    except BudgetExceeded:
        return response(503, {"error": "This demo’s monthly data allowance is used up. Trains already stored still work."})
    except Exception:
        print(traceback.format_exc())
        return response(500, {"error": "could not check this journey right now"})
    checked = plan["legs"]
    for i, leg in enumerate(checked):
        if not leg.get("ok"):
            return response(400, {"error": f"Train {legs[i]['train']}: {leg.get('error', 'could not be checked')}"})
    if len(checked) != len(legs):
        return response(400, {"error": "could not check these trains"})
    for leg in checked:
        if not leg["runs"]:
            return response(400, {"error": f"Train {leg['train']} does not run on that date."})
    for c in plan["connections"]:
        if not c.get("ok"):
            return response(400, {"error": c.get("error", "could not check a change between trains")})

    first, last = checked[0], checked[-1]
    ends = last["scheduled_arrival"] + timedelta(hours=1)
    if ends < now:
        return response(400, {"error": "This journey has already finished."})

    mine = active_for(email, now)
    key = plan_key(travel_date.isoformat(), legs)
    if any(plan_key(i["date"], i["legs"]) == key for i in mine):
        return response(409, {"error": "Already tracking this journey."})
    limit = int(os.environ.get("MAX_ACTIVE_JOURNEYS", "3"))
    if len(mine) >= limit:
        n = len(mine)
        return response(409, {"error": f"You’re already tracking {n} journey{'s' if n != 1 else ''}. Stop one first."})

    info = {
        "summary": build_summary(legs),
        "boardAt": first["scheduled_departure"].strftime(FMT),
        "alightAt": last["scheduled_arrival"].strftime(FMT),
        "endsAt": ends.strftime(FMT),
    }
    item = make_item(travel_date, legs, email=email, info=info)
    table("JOURNEY_TABLE").put_item(Item=to_dynamo(item))
    return response(201, {"journeyId": item["journeyId"]})


def lookup(event):
    """Used only by stop links from alert emails: the journey id itself is the key."""
    try:
        ids = json.loads(event.get("body") or "{}")["ids"]
    except (ValueError, KeyError, TypeError):
        return response(400, {"error": "send the journey ids to look up"})
    if (not isinstance(ids, list) or len(ids) > 20
            or not all(isinstance(i, str) and ID_RE.match(i) for i in ids)):
        return response(400, {"error": "bad journey ids"})
    store, now = table("JOURNEY_TABLE"), now_ist()
    found, gone = [], []
    for jid in dict.fromkeys(ids):
        row = store.get_item(Key={"journeyId": jid}).get("Item")
        item = to_plain(row) if row else None
        if item and still_tracking(item, now):
            found.append(public_view(item))
        else:
            gone.append(jid)
    found.sort(key=lambda j: j.get("boardAt") or j.get("date") or "")
    return response(200, {"journeys": found, "gone": gone})


def stop(event):
    jid = (event.get("pathParameters") or {}).get("id", "")
    if not ID_RE.match(jid):
        return response(400, {"error": "bad journey id"})
    out = table("JOURNEY_TABLE").delete_item(Key={"journeyId": jid}, ReturnValues="ALL_OLD")
    return response(200, {"stopped": "Attributes" in out})


def session_code(event):
    try:
        email = normalize(json.loads(event.get("body") or "{}").get("email"))
    except (ValueError, AttributeError):
        email = None
    if not email:
        return response(400, {"error": "enter a valid email address"})
    topic = os.environ["TOPIC_ARN"]
    if subscription_status(sns_client(), topic, email) != "confirmed":
        return response(403, {"error": "confirm your email first"})
    meta, now = table("META_TABLE"), int(time.time())
    if not try_cooldown(meta, f"code#send#{email}", 60, now):
        return response(200, {"status": "wait"})
    code = new_code()
    store_code(meta, email, code, now)
    sns_client().publish(
        TopicArn=topic,
        Subject="RailRelay code",
        Message=f"Your RailRelay code is {code}. It works for 10 minutes. If you didn’t ask for it, you can ignore this email.",
        MessageAttributes={"recipient": {"DataType": "String", "StringValue": email}},
    )
    return response(200, {"status": "sent"})


def session_open(event):
    try:
        body = json.loads(event.get("body") or "{}")
        email = normalize(body.get("email"))
        code = str(body.get("code", "")).strip()
    except (ValueError, AttributeError):
        email, code = None, ""
    if not email or not re.fullmatch(r"\d{6}", code):
        return response(400, {"error": "enter the 6-digit code from the email"})
    meta, now = table("META_TABLE"), int(time.time())
    if not check_code(meta, email, code, now):
        return response(403, {"error": "That code is wrong or has expired. Ask for a new one."})
    return response(200, {"token": new_session(meta, email, now)})


def mine(event):
    try:
        body = json.loads(event.get("body") or "{}")
        email = normalize(body.get("email"))
        token = body.get("token")
    except (ValueError, AttributeError):
        email, token = None, None
    if not email:
        return response(400, {"error": "enter a valid email address"})
    if not check_session(table("META_TABLE"), email, token, int(time.time())):
        return response(403, NEEDS_CODE)
    found = sorted((public_view(i) for i in active_for(email, now_ist())),
                   key=lambda j: j.get("boardAt") or j.get("date") or "")
    return response(200, {"journeys": found})


def handler(event, context):
    route = event.get("routeKey", "")
    if route == "POST /journeys":
        return create(event)
    if route == "POST /journeys/lookup":
        return lookup(event)
    if route == "POST /journeys/{id}/stop":
        return stop(event)
    if route == "POST /session/code":
        return session_code(event)
    if route == "POST /session/open":
        return session_open(event)
    if route == "POST /journeys/mine":
        return mine(event)
    return response(404, {"error": "not found"})