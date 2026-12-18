import os
import time
from datetime import datetime, timedelta, timezone
import threading
_lock = threading.Lock()

import boto3

from . import railradar
from .budget import spend_one
from .converter import convert_train
from .railradar import fetch_live, fetch_train
from .routes import build_timetable
from .store import get_train, load_train_from_db, save_train

IST = timezone(timedelta(hours=5, minutes=30))
LIVE_TTL_SECONDS = 300
TIMETABLE_TTL_SECONDS = 300
_live_cache = {}
_tables = {}
_timetable = {"at": 0, "data": None}


def table(env_name):
    if env_name not in _tables:
        _tables[env_name] = boto3.resource("dynamodb").Table(os.environ[env_name])
    return _tables[env_name]


def _count_request():
    with _lock:
        spend_one(table("META_TABLE"))


railradar.HOOK = _count_request


def load_train(train_no):
    t = table("SCHEDULE_TABLE")
    return get_train(
        train_no,
        load=lambda n: load_train_from_db(t, n),
        save=lambda items: save_train(t, items),
        fetch_raw=fetch_train,
        convert=convert_train,
    )


def load_live(train_no, origin_date):
    today = datetime.now(IST).date()
    delta = (origin_date - today).days
    if delta > 1 or delta < -4:
        return None  # not started yet,or finished long ago
    key = (train_no, origin_date.isoformat())
    hit = _live_cache.get(key)
    if hit and time.time() - hit[0] < LIVE_TTL_SECONDS:
        return hit[1]
    try:
        data = fetch_live(train_no, origin_date.isoformat())
    except Exception as e:
        print("live fetch failed", train_no, repr(e))
        data = None
    _live_cache[key] = (time.time(), data)
    return data


def load_timetable():
    now = time.time()
    if _timetable["data"] is not None and now - _timetable["at"] < TIMETABLE_TTL_SECONDS:
        return _timetable["data"]
    t = table("SCHEDULE_TABLE")
    items, kwargs = [], {}
    while True:
        page = t.scan(**kwargs)
        items.extend(page["Items"])
        if "LastEvaluatedKey" not in page:
            break
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]
    data = build_timetable(items)
    _timetable.update(at=now, data=data)
    return data