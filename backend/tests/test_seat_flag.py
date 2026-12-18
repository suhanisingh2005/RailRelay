import json
import sys

sys.path.insert(0, "backend")

from availability_api import app as avail  # noqa: E402


def test_seat_counts_are_off_by_default(monkeypatch):
    monkeypatch.delenv("SEAT_COUNTS", raising=False)
    event = {"queryStringParameters": {
        "train": "12398", "from": "NDLS", "to": "PRYJ", "date": "2026-12-20", "class": "3A"}}
    out = avail.handler(event, None)
    body = json.loads(out["body"])
    assert out["statusCode"] == 200
    assert body["kind"] == "unknown" and "paid" in body["reason"]