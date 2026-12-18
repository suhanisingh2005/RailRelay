import uuid
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal


def make_item(travel_date, legs, now=None, email=None, info=None):
    now = now or datetime.now(timezone.utc)
    expires = datetime.combine(travel_date + timedelta(days=3), time.min, tzinfo=timezone.utc)
    expires = max(expires, now + timedelta(days=1))
    item = {
        "journeyId": uuid.uuid4().hex[:12],
        "date": travel_date.isoformat(),
        "legs": legs,
        "active": True,
        "state": {},
        "createdAt": now.isoformat(),
        "ttl": int(expires.timestamp()),
    }
    if email:
        item["email"] = email
    if info:
        item.update(info)
    return item


def to_plain(x):
    if isinstance(x, Decimal):
        return int(x) if x == x.to_integral_value() else float(x)
    if isinstance(x, dict):
        return {k: to_plain(v) for k, v in x.items()}
    if isinstance(x, list):
        return [to_plain(v) for v in x]
    return x


def build_summary(legs):
    segments, prev_to = [], None
    for leg in legs:
        if prev_to is not None and leg["from"] == prev_to:
            segments[-1].append(leg["to"])
        else:
            segments.append([leg["from"], leg["to"]])
        prev_to = leg["to"]
    return " | ".join("→".join(s) for s in segments)


def plan_key(date_iso, legs):
    return (date_iso, tuple((l["train"], l["from"], l["to"], l.get("transfer")) for l in legs))


def still_tracking(item, now):
    if not item.get("active"):
        return False
    ends = item.get("endsAt")
    if ends:
        return ends >= now.strftime("%Y-%m-%dT%H:%M:%S")
    return date.fromisoformat(item["date"]) >= now.date() - timedelta(days=1)


def public_view(item):
    legs = item.get("legs") or []
    return {
        "journeyId": item["journeyId"],
        "date": item.get("date"),
        "summary": item.get("summary") or (build_summary(legs) if legs else ""),
        "boardAt": item.get("boardAt"),
        "alightAt": item.get("alightAt"),
    }


def scan_all(t):
    items, kwargs = [], {}
    while True:
        page = t.scan(**kwargs)
        items.extend(page["Items"])
        if "LastEvaluatedKey" not in page:
            return items
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]