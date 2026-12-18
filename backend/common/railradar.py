import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://api.railradar.in"
HOOK = None  # loaders.py sets this to count every request against the monthly budget


def _key():
    key = os.environ.get("RAILRADAR_API_KEY")
    if not key and Path(".env").exists():
        for line in Path(".env").read_text().splitlines():
            if line.startswith("RAILRADAR_API_KEY="):
                key = line.split("=", 1)[1].strip()
    if not key:
        raise RuntimeError("RAILRADAR_API_KEY is not set")
    return key


def _get(path, timeout=20):
    if HOOK:
        HOOK()
    req = urllib.request.Request(
        BASE + path,
        headers={"Authorization": f"Bearer {_key()}", "User-Agent": "railrelay/0.1"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def _get_or_none(path, timeout=20):
    try:
        return _get(path, timeout)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def fetch_train(train_no, timeout=20):
    return _get_or_none(f"/v1/trains/{train_no}?haltsOnly=true", timeout)


def fetch_between(frm, to, timeout=20):
    return _get_or_none(f"/v1/trains/between/{frm}/{to}", timeout)


def fetch_live(train_no, start_date=None):
    path = f"/v1/trains/{train_no}/live?haltsOnly=true"
    if start_date:
        path += f"&date={start_date}"
    return _get_or_none(path)


def fetch_seats(train_no, source, destination, journey_date, class_code, quota="GN"):
    q = urllib.parse.urlencode({
        "source": source, "destination": destination,
        "journeyDate": journey_date, "classCode": class_code, "quotaCode": quota,
    })
    return _get_or_none(f"/v1/trains/{train_no}/seats?{q}")