import json
import re
import sys
from datetime import datetime, timedelta

import pytest

sys.path.insert(0, "backend")

from journeys_api import app as journeys  # noqa: E402
from backend.common.journeys import build_summary, plan_key, public_view, still_tracking  # noqa: E402
from backend.common.session import check_session as real_check_session  # noqa: E402

ALL = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
TOMORROW = (datetime.now(journeys.IST).date() + timedelta(days=1)).isoformat()


def stop(code, seq, arr=None, dep=None):
    s = {"stationCode": code, "seq": seq}
    if arr:
        s["arrival"], s["arrivalDayOffset"] = arr, 0
    if dep:
        s["departure"], s["departureDayOffset"] = dep, 0
    return s


def summary(no):
    return {"trainNo": no, "seq": 0, "name": "Train " + no, "runDays": ALL}


TRAINS = {
    "11111": [summary("11111"), stop("NDLS", 1, dep="16:00"), stop("CNB", 2, arr="20:50")],
    "22222": [summary("22222"), stop("CNB", 1, dep="21:35"), stop("PRYJ", 2, arr="23:55")],
    "55555": [summary("55555"), stop("CPA", 1, dep="22:00"), stop("PRYJ", 2, arr="23:59")],
}
A = [{"train": "11111", "from": "NDLS", "to": "CNB"}]
B = A + [{"train": "22222", "from": "CNB", "to": "PRYJ"}]
C = [{"train": "22222", "from": "CNB", "to": "PRYJ"}]


class FakeTable:
    def __init__(self):
        self.rows = {}

    def put_item(self, Item):
        self.rows[Item["journeyId"]] = Item

    def scan(self, **kw):
        return {"Items": list(self.rows.values())}

    def get_item(self, Key):
        row = self.rows.get(Key["journeyId"])
        return {"Item": row} if row else {}

    def delete_item(self, Key, ReturnValues=None):
        row = self.rows.pop(Key["journeyId"], None)
        return {"Attributes": row} if row else {}


class FakeSNS:
    def __init__(self):
        self.sent = []

    def publish(self, **kw):
        self.sent.append(kw)


class FakeMeta:
    def __init__(self):
        self.rows = {}

    def put_item(self, Item, **kw):
        self.rows[Item["pk"]] = dict(Item)

    def get_item(self, Key):
        row = self.rows.get(Key["pk"])
        return {"Item": dict(row)} if row else {}

    def update_item(self, Key, UpdateExpression, ExpressionAttributeValues):
        self.rows[Key["pk"]]["tries"] += ExpressionAttributeValues[":one"]

    def delete_item(self, Key):
        self.rows.pop(Key["pk"], None)


@pytest.fixture
def store(monkeypatch):
    t = FakeTable()
    monkeypatch.setenv("TOPIC_ARN", "arn:topic")
    monkeypatch.setenv("MAX_ACTIVE_JOURNEYS", "3")
    monkeypatch.setattr(journeys, "table", lambda name: t)
    monkeypatch.setattr(journeys, "sns_client", lambda: None)
    monkeypatch.setattr(journeys, "subscription_status", lambda *a: "confirmed")
    monkeypatch.setattr(journeys, "check_session", lambda meta, email, token, now: token == "good")
    monkeypatch.setattr(journeys, "load_train", lambda no: TRAINS.get(no))
    return t


def create(legs, email="A@b.com", token="good"):
    body = {"date": TOMORROW, "email": email, "legs": legs}
    if token:
        body["token"] = token
    return journeys.handler({"routeKey": "POST /journeys", "body": json.dumps(body)}, None)


def post(route, body=None, path=None):
    return journeys.handler({"routeKey": route, "body": json.dumps(body or {}), "pathParameters": path}, None)


def test_tracking_needs_a_session_code(store):
    for token in (None, "bad"):
        out = create(A, token=token)
        assert out["statusCode"] == 403 and json.loads(out["body"])["needsCode"] is True
    assert store.rows == {}


def test_unconfirmed_email_is_refused(store, monkeypatch):
    monkeypatch.setattr(journeys, "subscription_status", lambda *a: "pending")
    assert create(A)["statusCode"] == 403 and store.rows == {}


def test_create_saves_times_and_summary(store):
    assert create(B)["statusCode"] == 201
    row = next(iter(store.rows.values()))
    assert row["email"] == "a@b.com" and row["summary"] == "NDLS→CNB→PRYJ"
    assert row["boardAt"] == f"{TOMORROW}T16:00:00" and row["alightAt"] == f"{TOMORROW}T23:55:00"


def test_duplicate_is_refused(store):
    assert create(A)["statusCode"] == 201
    out = create(A, email="a@b.com")
    assert out["statusCode"] == 409 and "Already tracking" in json.loads(out["body"])["error"]
    assert create(A, email="other@b.com")["statusCode"] == 201


def test_cap_is_enforced(store, monkeypatch):
    monkeypatch.setenv("MAX_ACTIVE_JOURNEYS", "2")
    assert create(A)["statusCode"] == 201
    assert create(B)["statusCode"] == 201
    out = create(C)
    assert out["statusCode"] == 409 and "2 journeys" in json.loads(out["body"])["error"]


def test_invalid_plans_are_refused(store):
    assert create([{"train": "99999", "from": "NDLS", "to": "CNB"}])["statusCode"] == 400
    assert create([{"train": "11111", "from": "NDLS", "to": "PRYJ"}])["statusCode"] == 400


def test_change_between_stations_needs_a_travel_time(store):
    legs = A + [{"train": "55555", "from": "CPA", "to": "PRYJ"}]
    assert create(legs)["statusCode"] == 400
    legs[1]["transfer"] = 45
    assert create(legs)["statusCode"] == 201


def test_stop_link_lookup_and_stop_need_no_code(store):
    jid = json.loads(create(A)["body"])["journeyId"]
    out = json.loads(post("POST /journeys/lookup", {"ids": [jid, "aaaaaaaaaaaa"]})["body"])
    assert [j["journeyId"] for j in out["journeys"]] == [jid] and out["gone"] == ["aaaaaaaaaaaa"]
    assert "email" not in out["journeys"][0]
    assert json.loads(post("POST /journeys/{id}/stop", path={"id": jid})["body"]) == {"stopped": True}
    assert json.loads(post("POST /journeys/{id}/stop", path={"id": jid})["body"]) == {"stopped": False}


def test_bad_ids_are_rejected(store):
    assert post("POST /journeys/lookup", {"ids": ["zz"]})["statusCode"] == 400
    assert post("POST /journeys/{id}/stop", path={"id": "zz"})["statusCode"] == 400


def test_session_flow_code_token_list(store, monkeypatch):
    meta, sns = FakeMeta(), FakeSNS()
    jid = json.loads(create(A)["body"])["journeyId"]  # created with the fake session
    monkeypatch.setattr(journeys, "table", lambda name: meta if name == "META_TABLE" else store)
    monkeypatch.setattr(journeys, "sns_client", lambda: sns)
    monkeypatch.setattr(journeys, "check_session", real_check_session)

    assert json.loads(post("POST /session/code", {"email": "a@b.com"})["body"]) == {"status": "sent"}
    msg = sns.sent[0]
    assert msg["MessageAttributes"]["recipient"]["StringValue"] == "a@b.com"
    code = re.search(r"\d{6}", msg["Message"]).group()
    assert post("POST /session/open", {"email": "a@b.com", "code": "000000"})["statusCode"] == 403
    token = json.loads(post("POST /session/open", {"email": "A@b.com", "code": code})["body"])["token"]

    mine = json.loads(post("POST /journeys/mine", {"email": "a@b.com", "token": token})["body"])
    assert [j["journeyId"] for j in mine["journeys"]] == [jid]
    assert post("POST /journeys/mine", {"email": "a@b.com", "token": "nope"})["statusCode"] == 403
    assert post("POST /journeys/mine", {"email": "other@b.com", "token": token})["statusCode"] == 403
    assert create(C, email="other@b.com", token=token)["statusCode"] == 403  # token is tied to one email
    assert create(C, email="a@b.com", token=token)["statusCode"] == 201


def test_code_is_only_sent_to_confirmed_emails(store, monkeypatch):
    monkeypatch.setattr(journeys, "subscription_status", lambda *a: "pending")
    monkeypatch.setattr(journeys, "table", lambda name: FakeMeta())
    assert post("POST /session/code", {"email": "a@b.com"})["statusCode"] == 403


def test_helpers():
    legs = [{"train": "1", "from": "NDLS", "to": "CNB"}, {"train": "2", "from": "CNB", "to": "BSB"}]
    assert build_summary(legs) == "NDLS→CNB→BSB"
    assert build_summary([legs[0], {"train": "2", "from": "NZM", "to": "BSB"}]) == "NDLS→CNB | NZM→BSB"
    assert plan_key("2026-12-14", legs) == plan_key("2026-12-14", [dict(l) for l in legs])
    now = datetime(2026, 12, 14, 10, 0)
    assert still_tracking({"active": True, "endsAt": "2026-12-14T23:00:00"}, now)
    assert not still_tracking({"active": True, "endsAt": "2026-12-14T09:00:00"}, now)
    assert not still_tracking({"active": False, "endsAt": "2026-12-14T23:00:00"}, now)
    assert still_tracking({"active": True, "date": "2026-12-14"}, now)
    assert not still_tracking({"active": True, "date": "2026-12-10"}, now)
    assert "email" not in public_view({"journeyId": "x", "email": "a@b.com"})